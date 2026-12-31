use std::collections::BTreeSet;

// Edit this rule to recognize more task markers. / 可在此扩展待办规则。
fn is_task(line: &str) -> bool {
    line.starts_with("- [ ] ")
        || line.starts_with("待办")
        || line
            .split(|c: char| !c.is_alphanumeric() && c != '_')
            .any(|word| word.eq_ignore_ascii_case("TODO"))
}

fn inspect<'a>(documents: impl IntoIterator<Item = &'a str>) -> String {
    let (mut files, mut bytes, mut paragraphs, mut todo) = (0, 0, 0, 0);
    let mut seen = BTreeSet::new();

    for text in documents {
        files += 1;
        bytes += text.len();
        let mut paragraph = String::new();
        // The final blank line flushes each document independently.
        // 在文档边界补一个空行，避免把两个文档拼成一个段落。
        for line in text.lines().map(str::trim).chain([""]) {
            if line.is_empty() {
                if !paragraph.is_empty() {
                    paragraphs += 1;
                    seen.insert(std::mem::take(&mut paragraph));
                }
            } else {
                todo += usize::from(is_task(line));
                if !paragraph.is_empty() {
                    paragraph.push('\n');
                }
                paragraph.push_str(line);
            }
        }
    }

    // Do not return file names, excerpts or fingerprints. / 不输出文件名、片段或指纹。
    let duplicates = paragraphs - seen.len();
    format!(
        "files={files} bytes={bytes} paragraphs={paragraphs} duplicates={duplicates} todo={todo}"
    )
}

fn app(input: &paos::Input) -> String {
    assert!(input.resources.is_none(), "unexpected resource snapshot");
    inspect(input.files.iter().map(|f| f.text.as_str()))
}

paos::export!(app);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn inspector_report_excludes_file_names_and_prior_state() {
        let input = paos::Input {
            files: vec![paos::File {
                name: "private.txt".into(),
                text: "TODO 甲".into(),
            }],
            resources: None,
            prior: "no copy".into(),
        };
        assert_eq!(
            app(&input),
            "files=1 bytes=8 paragraphs=1 duplicates=0 todo=1"
        );
    }

    #[test]
    fn empty_scope_and_empty_files_differ() {
        assert_eq!(
            inspect([]),
            "files=0 bytes=0 paragraphs=0 duplicates=0 todo=0"
        );
        assert_eq!(
            inspect(["", "\n  "]),
            "files=2 bytes=3 paragraphs=0 duplicates=0 todo=0"
        );
    }

    #[test]
    fn unicode_and_repeated_paragraphs_across_documents() {
        let docs = ["  甲\r\n乙  \r\n\r\n丙", "甲\n乙\n\n甲\n乙", "甲 乙"];
        let bytes: usize = docs.iter().map(|s| s.len()).sum();
        assert_eq!(
            inspect(docs),
            format!("files=3 bytes={bytes} paragraphs=5 duplicates=2 todo=0")
        );
    }

    #[test]
    fn one_task_per_marked_line_and_no_raw_text() {
        assert_eq!(
            inspect(["TODO TODO\nprivate-keyword"]),
            "files=1 bytes=25 paragraphs=1 duplicates=0 todo=1"
        );
        assert!(is_task("- [ ] task"));
        assert!(is_task("待办：检查"));
        assert!(is_task("Meet (Todo)"));
        assert!(!is_task("TODOS TODAY TODO_1"));
        assert!(!is_task("- [x] resolved"));
    }

    #[test]
    fn end_of_file_does_not_join_documents() {
        assert_eq!(
            inspect(["a", "b", "a\nb"]),
            "files=3 bytes=5 paragraphs=3 duplicates=0 todo=0"
        );
    }
}
