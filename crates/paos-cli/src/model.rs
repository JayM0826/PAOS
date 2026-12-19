//! Local diagnostic labels only. 本地分类结果不授予任何权限。
use std::collections::BTreeMap;

const LABELS: [&str; 3] = ["system", "service", "task"];
type Gram = (char, char);

fn valid(text: &str) -> bool {
    text.len() <= 96 && !text.trim().is_empty() && !text.chars().any(char::is_control)
}

fn features(text: &str, context: bool) -> impl Iterator<Item = Gram> + '_ {
    // NUL cannot occur in validated text. Keep bigrams within words.
    let mut previous = None;
    text.chars().flat_map(move |ch| {
        let current = ch.is_alphanumeric().then(|| ch.to_ascii_lowercase());
        let pair = previous.zip(current).filter(|_| context);
        previous = current;
        current.map(|c| ('\0', c)).into_iter().chain(pair)
    })
}

pub(crate) fn predict(
    text: &str,
    profile: &str,
    samples: &[(&str, &str)],
    stop: &dyn Fn() -> bool,
) -> std::result::Result<&'static str, &'static str> {
    let check = || if stop() { Err("CANCELED") } else { Ok(()) };
    check()?;
    let context = match profile {
        "compact" => false,
        "context" => true,
        _ => return Err("UNAVAILABLE"),
    };
    if samples.is_empty() {
        return Err("UNAVAILABLE");
    }
    if samples.len() > 128 || !valid(text) {
        return Err("INVALID");
    }

    // Fit one count centroid per label. Update squared norms by (n+1)^2 - n^2.
    let mut counts = BTreeMap::<Gram, [u32; 3]>::new();
    let mut norms = [0u128; 3];
    for &(input, label) in samples {
        check()?;
        let class = LABELS.iter().position(|&s| s == label).ok_or("INVALID")?;
        if !valid(input) {
            return Err("INVALID");
        }
        let before = norms[class];
        for gram in features(input, context) {
            let n = &mut counts.entry(gram).or_default()[class];
            norms[class] += 2 * u128::from(*n) + 1;
            *n += 1;
        }
        if norms[class] == before {
            return Err("INVALID");
        }
    }

    let mut dots = [0u128; 3];
    for gram in features(text, context) {
        check()?;
        if let Some(row) = counts.get(&gram) {
            for (dot, &n) in dots.iter_mut().zip(row) {
                *dot += u128::from(n);
            }
        }
    }

    // Compare squared cosines exactly, omitting the common query norm.
    // At most 191 query and 128 * 191 training grams keep products below 2^76.
    let (mut best, mut denominator) = (0, 1);
    let mut answer = "unknown";
    for ((label, dot), norm) in LABELS.into_iter().zip(dots).zip(norms) {
        check()?;
        if dot == 0 {
            continue;
        }
        let score = dot * dot;
        match (score * denominator).cmp(&(best * norm)) {
            std::cmp::Ordering::Greater => {
                (best, denominator) = (score, norm);
                answer = label;
            }
            std::cmp::Ordering::Equal => answer = "unknown",
            std::cmp::Ordering::Less => {}
        }
    }
    check()?;
    Ok(answer)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;

    #[test]
    fn predictions_follow_training_labels() {
        for profile in ["compact", "context"] {
            for (a, b) in [("system", "task"), ("task", "system")] {
                let data = [("RAM", a), ("任务", b), ("服务", "service")];
                let classify = |s| predict(s, profile, &data, &|| false);
                assert_eq!(classify("ram info"), Ok(a));
                assert_eq!(classify("查任务"), Ok(b));
                assert_eq!(classify("查服务"), Ok("service"));
                assert_eq!(classify("xyz"), Ok("unknown"));
            }
        }
    }

    #[test]
    fn context_resolves_unigram_tie() {
        let data = [("ab", "service"), ("ba", "system")];
        assert_eq!(predict("abc", "compact", &data, &|| false), Ok("unknown"));
        assert_eq!(predict("abc", "context", &data, &|| false), Ok("service"));
    }

    #[test]
    fn validates_limits_and_training() {
        let run = |s: &str, data: &[(&str, &str)]| predict(s, "context", data, &|| false);
        let full = "a".repeat(96);
        let data = [(full.as_str(), "task"); 128];
        assert_eq!(run(&full, &data), Ok("task"));
        assert_eq!(run("a", &[]), Err("UNAVAILABLE"));
        assert_eq!(predict("a", "other", &data, &|| false), Err("UNAVAILABLE"));
        assert_eq!(run("a", &[("a", "task"); 129]), Err("INVALID"));
        assert_eq!(run("a", &[("a", "unknown")]), Err("INVALID"));
        for bad in ["", "  ", "a\0", "a\n", &"任".repeat(33)] {
            assert_eq!(run(bad, &data), Err("INVALID"));
            assert_eq!(run("a", &[(bad, "task")]), Err("INVALID"));
        }
    }

    #[test]
    fn stops_before_fit_between_samples_and_during_scoring() {
        let data = [("a", "task"), ("b", "system")];
        for limit in [1, 3, 5] {
            let calls = Cell::new(0);
            let stop = || {
                calls.set(calls.get() + 1);
                calls.get() >= limit
            };
            assert_eq!(predict("aaa", "compact", &data, &stop), Err("CANCELED"));
            assert_eq!(calls.get(), limit);
        }
    }
}
