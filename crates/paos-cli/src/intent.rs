use serde_json::{json, Value};
use std::time::Instant;

const MAX_BYTES: usize = 96;

fn validate(text: &str) -> Result<(), &'static str> {
    if text.len() > MAX_BYTES || text.trim().is_empty() || text.chars().any(char::is_control) {
        return Err("INVALID");
    }
    Ok(())
}

pub(crate) fn decode_hex(frame: &str) -> Result<String, &'static str> {
    fn digit(byte: u8) -> Result<u8, &'static str> {
        match byte {
            b'0'..=b'9' => Ok(byte - b'0'),
            b'a'..=b'f' => Ok(byte - b'a' + 10),
            _ => Err("INVALID"),
        }
    }

    if !(2..=2 * MAX_BYTES).contains(&frame.len()) || !frame.len().is_multiple_of(2) {
        return Err("INVALID");
    }
    let mut bytes = Vec::with_capacity(frame.len() / 2);
    for pair in frame.as_bytes().as_chunks::<2>().0 {
        bytes.push(digit(pair[0])? << 4 | digit(pair[1])?);
    }
    let text = String::from_utf8(bytes).map_err(|_| "INVALID")?;
    validate(&text)?;
    Ok(text)
}

pub(crate) fn infer(
    text: &str,
    profile: &str,
    budget_kib: u64,
    stop: &dyn Fn() -> bool,
) -> Result<Value, &'static str> {
    // Scratch admission estimates only. Physical RAM usage is neither measured nor capped.
    // 仅按暂存空间估算值准入，未测量或限制实际物理内存。
    let estimated_kib: u64 = match profile {
        "compact" => 4096,
        "context" => 8192,
        _ => return Err("UNAVAILABLE"),
    };
    if budget_kib < estimated_kib {
        return Err("RESOURCE_LIMIT");
    }
    validate(text)?;
    if stop() {
        return Err("CANCELED");
    }
    let start = Instant::now();
    let label = crate::model::predict(text, profile, crate::corpus::TRAIN, stop)?;
    let elapsed_us = u64::try_from(start.elapsed().as_micros()).map_err(|_| "RESOURCE_LIMIT")?;
    if stop() {
        return Err("CANCELED");
    }
    Ok(json!({
        "profile": profile,
        "label": label,
        "elapsed_us": elapsed_us,
        "budget_kib": budget_kib,
        "estimated_kib": estimated_kib,
        "mode": "LOCAL_INTENT"
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_trailing_half_byte_after_valid_text() {
        assert_eq!(decode_hex("61f"), Err("INVALID"));
    }

    #[test]
    fn strict_frames() {
        assert_eq!(decode_hex("61").unwrap(), "a");
        assert_eq!(decode_hex(&"e4b8ad".repeat(32)).unwrap(), "中".repeat(32));
        assert_eq!(decode_hex(&"61".repeat(97)), Err("INVALID"));
        for frame in [
            "", "a", "abc", "6A", "6g", "+1", "61\n", "ff", "e4b8", "20", "e38080", "0061", "610a",
            "61c285",
        ] {
            assert_eq!(decode_hex(frame), Err("INVALID"));
        }
    }

    #[test]
    fn refuse_before_prediction() {
        let unexpected = || panic!("unexpected stop poll before admission");
        for (profile, limit) in [("compact", 4096), ("context", 8192)] {
            assert_eq!(
                infer("query", profile, limit - 1, &unexpected),
                Err("RESOURCE_LIMIT")
            );
            assert_eq!(infer("query", profile, limit, &|| true), Err("CANCELED"));
        }
        assert_eq!(
            infer("query", "missing", u64::MAX, &unexpected),
            Err("UNAVAILABLE")
        );
        for text in ["", " ", "a\0", &"中".repeat(33)] {
            assert_eq!(infer(text, "compact", 4096, &unexpected), Err("INVALID"));
        }
    }
}
