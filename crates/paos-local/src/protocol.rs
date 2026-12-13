use paos_types::{valid_id, Code, Reading, Receipt};
use serde::de::{value::MapAccessDeserializer, MapAccess, Visitor};
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::json;
use std::fmt;
use std::io::{self, Read, Write};
use std::marker::PhantomData;
use time::{format_description::well_known::Rfc3339, Duration, OffsetDateTime};

pub const MAX_FRAME: usize = 16_384;
const MAX_DEPTH: usize = 16;
const PROFILE: &str = "paos-local-mock";
const VERSION: &str = "0.1";
const METHOD: &str = "capability.invoke";
const MAX_MESSAGE_AGE: Duration = Duration::seconds(30);
const MAX_FUTURE_SKEW: Duration = Duration::seconds(2);

pub fn read_frame(reader: &mut impl Read) -> io::Result<Vec<u8>> {
    let mut header = [0; 4];
    reader.read_exact(&mut header)?;
    let length = check_frame_length(u32::from_be_bytes(header) as usize)?;
    let mut frame = vec![0; length];
    reader.read_exact(&mut frame)?;
    Ok(frame)
}

pub fn write_frame(writer: &mut impl Write, bytes: &[u8]) -> io::Result<()> {
    let length = check_frame_length(bytes.len())? as u32;
    writer.write_all(&length.to_be_bytes())?;
    writer.write_all(bytes)?;
    writer.flush()
}

fn check_frame_length(length: usize) -> io::Result<usize> {
    if (1..=MAX_FRAME).contains(&length) {
        Ok(length)
    } else {
        Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid local frame length",
        ))
    }
}

// Check nesting before deserializing. Delimiters inside quoted strings are
// ignored, with backslash consuming one escaped byte. Serde validates syntax.
fn check_depth(bytes: &[u8]) -> Result<(), Code> {
    let mut depth = 0usize;
    let mut quoted = false;
    let mut escaped = false;
    for &byte in bytes {
        if quoted {
            if escaped {
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'"' {
                quoted = false;
            }
            continue;
        }

        match byte {
            b'"' => quoted = true,
            b'{' | b'[' => {
                depth += 1;
                if depth > MAX_DEPTH {
                    return Err(Code::InvalidArgument);
                }
            }
            b'}' | b']' => depth = depth.checked_sub(1).ok_or(Code::InvalidArgument)?,
            _ => {}
        }
    }
    Ok(())
}

fn decode<'a, T: Deserialize<'a>>(bytes: &'a [u8]) -> Result<T, Code> {
    check_frame_length(bytes.len()).map_err(|_| Code::InvalidArgument)?;
    let text = std::str::from_utf8(bytes).map_err(|_| Code::InvalidArgument)?;
    check_depth(bytes)?;
    // Decode closed structs directly. An intermediate JSON Value would
    // overwrite duplicate object keys before the shape checks could see them.
    let mut deserializer = serde_json::Deserializer::from_str(text);
    let value = deserialize_object(&mut deserializer).map_err(|_| Code::InvalidArgument)?;
    deserializer.end().map_err(|_| Code::InvalidArgument)?;
    Ok(value)
}

fn deserialize_object<'de, D, T>(deserializer: D) -> Result<T, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    // JSON structs normally also deserialize from positional arrays. The
    // negotiated profile requires objects at each structured position.
    struct Object<T>(PhantomData<T>);

    impl<'de, T: Deserialize<'de>> Visitor<'de> for Object<T> {
        type Value = T;

        fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
            formatter.write_str("a JSON object")
        }

        fn visit_map<A: MapAccess<'de>>(self, map: A) -> Result<T, A::Error> {
            T::deserialize(MapAccessDeserializer::new(map))
        }
    }

    deserializer.deserialize_map(Object(PhantomData))
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Hello {
    kind: String,
    profile: String,
    protocol_version: String,
    required_features: Vec<String>,
}

pub fn accept_hello(bytes: &[u8]) -> Result<Vec<u8>, Code> {
    let hello: Hello = decode(bytes)?;
    if hello.kind != "hello" {
        return Err(Code::InvalidArgument);
    }
    if hello.profile != PROFILE || hello.protocol_version != VERSION {
        return Err(Code::VersionMismatch);
    }
    if hello.required_features != [METHOD] {
        return Err(Code::Unsupported);
    }
    Ok(encode(json!({
        "kind": "hello-ack",
        "profile": PROFILE,
        "protocol_version": VERSION,
        "features": [METHOD],
    })))
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
#[serde(bound(deserialize = "B: Deserialize<'de>"))]
pub struct Envelope<B> {
    kind: String,
    schema_version: String,
    protocol_version: String,
    message_type: String,
    pub id: String,
    pub domain_id: String,
    pub correlation_id: String,
    pub sender_id: String,
    pub recipient_id: String,
    sent_at: String,
    method: String,
    #[serde(deserialize_with = "deserialize_object")]
    pub body: B,
}

pub type InvocationEnvelope = Envelope<Invocation>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum FreshnessFailure {
    Stale,
    Future,
    InvalidArgument,
    Unavailable,
}

impl FreshnessFailure {
    pub(crate) fn code(self) -> Code {
        match self {
            Self::Stale | Self::Future | Self::InvalidArgument => Code::InvalidArgument,
            Self::Unavailable => Code::Unavailable,
        }
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Invocation {
    pub invocation_id: String,
    pub idempotency_key: String,
    pub run_id: String,
    pub capability_id: String,
    pub instance_id: String,
    pub capability_version: String,
    pub grant_id: String,
    #[serde(deserialize_with = "deserialize_object")]
    arguments: Arguments,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Arguments {
    unit: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HelloAck {
    kind: String,
    profile: String,
    protocol_version: String,
    features: Vec<String>,
}

pub fn verify_ack(bytes: &[u8]) -> Result<(), Code> {
    let ack: HelloAck = decode(bytes)?;
    if ack.kind != "hello-ack" {
        return Err(Code::InvalidArgument);
    }
    if ack.profile != PROFILE || ack.protocol_version != VERSION {
        return Err(Code::VersionMismatch);
    }
    if ack.features != [METHOD] {
        return Err(Code::Unsupported);
    }
    Ok(())
}

impl<B> Envelope<B> {
    fn validate(&self, message_type: &str) -> Result<(), Code> {
        if self.kind != "envelope" || self.message_type != message_type {
            return Err(Code::InvalidArgument);
        }
        if self.schema_version != VERSION || self.protocol_version != VERSION {
            return Err(Code::VersionMismatch);
        }
        if self.method != METHOD {
            return Err(Code::Unsupported);
        }
        if ![
            &self.id,
            &self.domain_id,
            &self.correlation_id,
            &self.sender_id,
            &self.recipient_id,
        ]
        .into_iter()
        .all(|id| valid_outer_id(id))
            || !valid_id(&self.correlation_id)
            || !self.sent_at.ends_with('Z')
            || OffsetDateTime::parse(&self.sent_at, &Rfc3339).is_err()
        {
            return Err(Code::InvalidArgument);
        }
        Ok(())
    }

    pub(crate) fn validate_freshness(&self, now: OffsetDateTime) -> Result<(), Code> {
        self.freshness_failure(now).map_err(FreshnessFailure::code)
    }

    pub(crate) fn freshness_failure(
        &self,
        now: OffsetDateTime,
    ) -> Result<(), FreshnessFailure> {
        check_message_freshness_detail(&self.sent_at, now)
    }
}

pub(crate) fn check_message_freshness(sent_at: &str, now: OffsetDateTime) -> Result<(), Code> {
    check_message_freshness_detail(sent_at, now).map_err(FreshnessFailure::code)
}

fn check_message_freshness_detail(
    sent_at: &str,
    now: OffsetDateTime,
) -> Result<(), FreshnessFailure> {
    let sent_at = OffsetDateTime::parse(sent_at, &Rfc3339)
        .map_err(|_| FreshnessFailure::InvalidArgument)?;
    let oldest = now
        .checked_sub(MAX_MESSAGE_AGE)
        .ok_or(FreshnessFailure::Unavailable)?;
    let newest = now
        .checked_add(MAX_FUTURE_SKEW)
        .ok_or(FreshnessFailure::Unavailable)?;
    if sent_at < oldest {
        Err(FreshnessFailure::Stale)
    } else if sent_at > newest {
        Err(FreshnessFailure::Future)
    } else {
        Ok(())
    }
}

pub fn parse_request(bytes: &[u8]) -> Result<InvocationEnvelope, Code> {
    let request: InvocationEnvelope = decode(bytes)?;
    request.validate("request")?;
    let body = &request.body;
    if ![
        &body.invocation_id,
        &body.idempotency_key,
        &body.run_id,
        &body.capability_id,
        &body.instance_id,
        &body.grant_id,
    ]
    .into_iter()
    .all(|id| valid_id(id))
        || !valid_capability_version(&body.capability_version)
        || body.arguments.unit != "celsius"
    {
        return Err(Code::InvalidArgument);
    }
    Ok(request)
}

fn valid_outer_id(id: &str) -> bool {
    let Some((kind, value)) = id.split_once(':') else {
        return false;
    };
    id.len() <= 128
        && kind.starts_with(|c: char| c.is_ascii_lowercase())
        && kind
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b"_-".contains(&b))
        && !value.is_empty()
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
}

fn valid_capability_version(version: &str) -> bool {
    if version.len() > 64 {
        return false;
    }
    let numbers = if let Some((numbers, suffix)) = version.split_once('-') {
        if suffix.is_empty()
            || !suffix
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b".-".contains(&b))
        {
            return false;
        }
        numbers
    } else {
        version
    };
    let mut count = 0;
    for part in numbers.split('.') {
        if part.is_empty() || !part.bytes().all(|b| b.is_ascii_digit()) {
            return false;
        }
        count += 1;
    }
    (2..=3).contains(&count)
}

#[derive(Debug, PartialEq)]
pub enum Reply {
    Success(Receipt),
    Failure(serde_json::Value),
}

#[derive(Deserialize)]
#[serde(untagged)]
enum ResponseBody {
    Success(SuccessBody),
    Failure(FailureBody),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SuccessBody {
    #[serde(deserialize_with = "deserialize_object")]
    result: WireReceipt,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WireReceipt {
    invocation_id: String,
    run_id: String,
    #[serde(deserialize_with = "deserialize_object")]
    result: Reading,
    replayed: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FailureBody {
    #[serde(deserialize_with = "deserialize_object")]
    error: WireError,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct WireError {
    code: Code,
    message: String,
    retryable: bool,
    correlation_id: String,
}

pub fn parse_response(
    bytes: &[u8],
    request: &InvocationEnvelope,
    now: OffsetDateTime,
) -> Result<Reply, Code> {
    let reply: Envelope<ResponseBody> = decode(bytes)?;
    reply.validate("response")?;
    match reply.validate_freshness(now) {
        Ok(()) => {}
        Err(Code::InvalidArgument) => return Err(Code::Unavailable),
        Err(code) => return Err(code),
    }
    if reply.id == request.id
        || reply.domain_id != request.domain_id
        || reply.correlation_id != request.correlation_id
        || reply.sender_id != request.recipient_id
        || reply.recipient_id != request.sender_id
    {
        return Err(Code::InvalidArgument);
    }
    match reply.body {
        ResponseBody::Success(SuccessBody { result }) => {
            if result.invocation_id != request.body.invocation_id
                || result.run_id != request.body.run_id
                || !result.result.simulated
                || result.result.unit != "celsius"
                || result.result.temperature != 25.3
            {
                return Err(Code::InvalidArgument);
            }
            Ok(Reply::Success(Receipt {
                invocation_id: result.invocation_id,
                run_id: result.run_id,
                result: result.result,
                replayed: result.replayed,
            }))
        }
        ResponseBody::Failure(FailureBody { error }) => {
            if error.correlation_id != request.correlation_id
                || !(1..=256).contains(&error.message.chars().count())
            {
                return Err(Code::InvalidArgument);
            }
            serde_json::to_value(error)
                .map(Reply::Failure)
                .map_err(|_| Code::Internal)
        }
    }
}

pub enum InvocationFailure {
    DispatchBusy,
    Rejected(Code),
}

pub fn response(
    req: &InvocationEnvelope,
    response_id: &str,
    sent_at: &str,
    result: Result<Receipt, InvocationFailure>,
) -> Vec<u8> {
    let body = match result {
        Ok(receipt) => json!({ "result": receipt }),
        Err(failure) => {
            let (code, retryable) = match failure {
                InvocationFailure::DispatchBusy => (Code::ResourceExhausted, true),
                InvocationFailure::Rejected(code) => (code, code == Code::Unavailable),
            };
            json!({
                "error": {
                    "code": code.as_str(),
                    "message": "Local invocation failed.",
                    "retryable": retryable,
                    "correlation_id": req.correlation_id,
                }
            })
        }
    };
    encode(json!({
        "kind": "envelope",
        "schema_version": VERSION,
        "protocol_version": VERSION,
        "message_type": "response",
        "id": response_id,
        "domain_id": req.domain_id,
        "correlation_id": req.correlation_id,
        "sender_id": req.recipient_id,
        "recipient_id": req.sender_id,
        "sent_at": sent_at,
        "method": METHOD,
        "body": body,
    }))
}

fn encode(value: serde_json::Value) -> Vec<u8> {
    serde_json::to_vec(&value).expect("JSON values can be encoded into an in-memory vector")
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;
    use std::io::Cursor;

    const HELLO: &[u8] = br#"{"kind":"hello","profile":"paos-local-mock","protocol_version":"0.1","required_features":["capability.invoke"]}"#;

    fn example(name: &str) -> Value {
        let examples: Value = serde_json::from_str(include_str!(
            "../../../spec/proposals/wp-002-envelope-examples.json"
        ))
        .unwrap();
        examples["messages"][name].clone()
    }

    fn sample() -> Value {
        example("invoke-request")
    }

    fn fixed_now() -> OffsetDateTime {
        OffsetDateTime::parse("2023-11-14T22:14:00Z", &Rfc3339).unwrap()
    }

    #[test]
    fn framed_messages_round_trip_within_bound() {
        let payload = vec![b'x'; MAX_FRAME];
        let mut frames = Vec::new();
        write_frame(&mut frames, &payload).unwrap();
        write_frame(&mut frames, b"next").unwrap();
        let mut cursor = Cursor::new(frames);
        assert_eq!(read_frame(&mut cursor).unwrap(), payload);
        assert_eq!(read_frame(&mut cursor).unwrap(), b"next");
    }

    #[test]
    fn invalid_headers_and_truncated_bodies_are_rejected() {
        for length in [0, MAX_FRAME as u32 + 1, u32::MAX] {
            assert_eq!(
                read_frame(&mut Cursor::new(length.to_be_bytes()))
                    .unwrap_err()
                    .kind(),
                io::ErrorKind::InvalidData,
            );
        }
        assert_eq!(
            read_frame(&mut Cursor::new([0, 0, 0, 2, b'x']))
                .unwrap_err()
                .kind(),
            io::ErrorKind::UnexpectedEof,
        );
        for payload in [vec![], vec![b'x'; MAX_FRAME + 1]] {
            let mut output = Vec::new();
            assert_eq!(
                write_frame(&mut output, &payload).unwrap_err().kind(),
                io::ErrorKind::InvalidData,
            );
            assert!(output.is_empty());
        }
    }

    #[test]
    fn hello_negotiates_only_the_fixed_profile() {
        let ack: Value = serde_json::from_slice(&accept_hello(HELLO).unwrap()).unwrap();
        assert_eq!(
            ack,
            json!({"kind":"hello-ack","profile":PROFILE,"protocol_version":VERSION,"features":[METHOD]})
        );
        let mut hello: Value = serde_json::from_slice(HELLO).unwrap();
        hello["required_features"] = json!([METHOD, METHOD]);
        assert_eq!(accept_hello(&encode(hello)), Err(Code::Unsupported));
        let duplicate = r#"{"kind":"hello","kind":"hello","profile":"paos-local-mock","protocol_version":"0.1","required_features":["capability.invoke"]}"#;
        assert_eq!(
            accept_hello(duplicate.as_bytes()),
            Err(Code::InvalidArgument)
        );
    }

    #[test]
    fn request_checks_direction_version_method_date_and_closed_arguments() {
        assert!(parse_request(&encode(sample())).is_ok());

        for (field, value, code) in [
            ("message_type", "response", Code::InvalidArgument),
            ("schema_version", "9.9", Code::VersionMismatch),
            ("method", "grant.issue", Code::Unsupported),
            ("method", "grant.revoke", Code::Unsupported),
            ("id", "invalid-id", Code::InvalidArgument),
            ("sent_at", "2023-02-29T22:14:00Z", Code::InvalidArgument),
            (
                "sent_at",
                "2023-11-14T22:14:00+00:00",
                Code::InvalidArgument,
            ),
        ] {
            let mut request = sample();
            request[field] = json!(value);
            assert_eq!(
                parse_request(&encode(request)).unwrap_err(),
                code,
                "{field}"
            );
        }

        let mut request = sample();
        request["body"]["arguments"]["unit"] = json!("fahrenheit");
        assert_eq!(
            parse_request(&encode(request)).unwrap_err(),
            Code::InvalidArgument
        );
    }

    #[test]
    fn freshness_window_accepts_inclusive_boundaries_and_rejects_outside() {
        let now = fixed_now();
        for timestamp in [
            "2023-11-14T22:13:30Z",
            "2023-11-14T22:14:00Z",
            "2023-11-14T22:14:02Z",
        ] {
            assert_eq!(
                check_message_freshness(timestamp, now),
                Ok(()),
                "{timestamp}"
            );
        }
        for timestamp in [
            "2023-11-14T22:13:29.999999999Z",
            "2023-11-14T22:14:02.000000001Z",
        ] {
            assert_eq!(
                check_message_freshness(timestamp, now),
                Err(Code::InvalidArgument),
                "{timestamp}"
            );
        }
        assert_eq!(
            check_message_freshness("not-a-time", now),
            Err(Code::InvalidArgument)
        );
    }

    #[test]
    fn request_rejects_unknown_duplicate_and_trailing_fields() {
        let mut unknown = sample();
        unknown["body"]["actor_id"] = json!("principal:claimed");
        assert_eq!(
            parse_request(&encode(unknown)).unwrap_err(),
            Code::InvalidArgument
        );

        let mut unknown = sample();
        unknown["extensions"] = json!({});
        assert_eq!(
            parse_request(&encode(unknown)).unwrap_err(),
            Code::InvalidArgument
        );

        let duplicate = sample().to_string().replace(
            r#""unit":"celsius""#,
            r#""unit":"celsius","unit":"celsius""#,
        );
        assert_eq!(
            parse_request(duplicate.as_bytes()).unwrap_err(),
            Code::InvalidArgument
        );

        let mut trailing = encode(sample());
        trailing.extend(b" {}");
        assert_eq!(parse_request(&trailing).unwrap_err(), Code::InvalidArgument);
        assert_eq!(parse_request(&[0xff]).unwrap_err(), Code::InvalidArgument);
    }

    #[test]
    fn objects_cannot_be_replaced_by_positional_arrays() {
        let positional_hello = json!(["hello", PROFILE, VERSION, [METHOD]]);
        assert_eq!(
            accept_hello(&encode(positional_hello)),
            Err(Code::InvalidArgument)
        );

        let mut request = sample();
        request["body"]["arguments"] = json!(["celsius"]);
        assert_eq!(
            parse_request(&encode(request)).unwrap_err(),
            Code::InvalidArgument
        );
    }

    #[test]
    fn depth_limit_excludes_quoted_delimiters() {
        let nested = |depth| format!("{}0{}", "[".repeat(depth), "]".repeat(depth));
        assert!(check_depth(nested(MAX_DEPTH).as_bytes()).is_ok());
        assert_eq!(
            check_depth(nested(MAX_DEPTH + 1).as_bytes()),
            Err(Code::InvalidArgument),
        );
        let quoted = format!("{{\"text\":{}}}", json!(r#"\\"{{{{{{[[[[[[[[[[[["#));
        assert!(check_depth(quoted.as_bytes()).is_ok());
    }

    #[test]
    fn client_validates_ack_and_correlated_replies() {
        let ack = accept_hello(HELLO).unwrap();
        assert_eq!(verify_ack(&ack), Ok(()));
        let duplicate_ack = r#"{"kind":"hello-ack","kind":"hello-ack","profile":"paos-local-mock","protocol_version":"0.1","features":["capability.invoke"]}"#;
        assert_eq!(
            verify_ack(duplicate_ack.as_bytes()),
            Err(Code::InvalidArgument)
        );

        let req = parse_request(&encode(sample())).unwrap();
        let reply = parse_response(&encode(example("invoke-success")), &req, fixed_now()).unwrap();
        let Reply::Success(receipt) = reply else {
            panic!("expected a receipt");
        };
        assert_eq!(receipt.invocation_id, req.body.invocation_id);
        assert_eq!(receipt.run_id, req.body.run_id);
        let reply = parse_response(&encode(example("invoke-revoked")), &req, fixed_now()).unwrap();
        let Reply::Failure(error) = reply else {
            panic!("expected a structured error");
        };
        assert_eq!(error["code"], "REVOKED");
    }

    #[test]
    fn client_rejects_invalid_receipt_shapes_and_mismatched_replies() {
        let req = parse_request(&encode(sample())).unwrap();
        let success = example("invoke-success");
        let revoked = example("invoke-revoked");
        let mut wrong_run = success.clone();
        wrong_run["body"]["result"]["run_id"] = json!("run:other");
        let mut wrong_reading = success.clone();
        wrong_reading["body"]["result"]["result"]["temperature"] = json!(25.4);
        let mut positional_reading = success.clone();
        positional_reading["body"]["result"]["result"] = json!([25.3, "celsius", true]);
        let mut wrong_route = success.clone();
        wrong_route["recipient_id"] = json!("principal:other");
        let mut mixed_body = success;
        mixed_body["body"]["error"] = revoked["body"]["error"].clone();
        let mut wrong_inner_correlation = revoked.clone();
        wrong_inner_correlation["body"]["error"]["correlation_id"] = json!("corr:other");
        let mut unknown_code = revoked.clone();
        unknown_code["body"]["error"]["code"] = json!("UNKNOWN");
        let duplicate_error = revoked.to_string().replace(
            r#""code":"REVOKED""#,
            r#""code":"REVOKED","code":"REVOKED""#,
        );
        assert_eq!(
            parse_response(duplicate_error.as_bytes(), &req, fixed_now()),
            Err(Code::InvalidArgument)
        );
        for invalid in [
            wrong_run,
            wrong_reading,
            positional_reading,
            wrong_route,
            mixed_body,
            wrong_inner_correlation,
            unknown_code,
        ] {
            assert_eq!(
                parse_response(&encode(invalid), &req, fixed_now()),
                Err(Code::InvalidArgument)
            );
        }
    }

    #[test]
    fn client_rejects_stale_or_future_responses() {
        let req = parse_request(&encode(sample())).unwrap();
        for timestamp in ["2023-11-14T22:13:30Z", "2023-11-14T22:14:02Z"] {
            let mut response = example("invoke-success");
            response["sent_at"] = serde_json::json!(timestamp);
            assert!(matches!(
                parse_response(&encode(response), &req, fixed_now()),
                Ok(Reply::Success(_))
            ));
        }
        for timestamp in ["2023-11-14T22:13:29Z", "2023-11-14T22:14:03Z"] {
            let mut response = example("invoke-success");
            response["sent_at"] = serde_json::json!(timestamp);
            assert_eq!(
                parse_response(&encode(response), &req, fixed_now()),
                Err(Code::Unavailable),
                "{timestamp}"
            );
        }
    }

    #[test]
    fn failure_response_matches_request_and_uses_canonical_error() {
        let req = parse_request(&encode(sample())).unwrap();
        let bytes = response(
            &req,
            "msg:denied",
            "2023-11-14T22:14:01Z",
            Err(InvocationFailure::Rejected(Code::Revoked)),
        );
        let reply: Value = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(reply["correlation_id"], req.correlation_id);
        assert_eq!(reply["sender_id"], req.recipient_id);
        assert_eq!(reply["recipient_id"], req.sender_id);
        assert_eq!(
            reply["body"]["error"],
            json!({
                "code": "REVOKED",
                "message": "Local invocation failed.",
                "retryable": false,
                "correlation_id": req.correlation_id,
            })
        );
    }

    #[test]
    fn dispatch_capacity_and_grant_quota_have_distinct_retry_flags() {
        let req = parse_request(&encode(sample())).unwrap();
        for (failure, retryable) in [
            (InvocationFailure::DispatchBusy, true),
            (InvocationFailure::Rejected(Code::ResourceExhausted), false),
        ] {
            let bytes = response(&req, "msg:exhausted", "2023-11-14T22:14:01Z", Err(failure));
            let Reply::Failure(error) = parse_response(&bytes, &req, fixed_now()).unwrap() else {
                panic!("expected a structured failure");
            };
            assert_eq!(error["code"], "RESOURCE_EXHAUSTED");
            assert_eq!(error["retryable"], retryable);
        }
    }
}
