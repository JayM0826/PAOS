//! Original local inquiry samples. Labels convey no authority.
//! 本地查询原创样本。分类标签不授予权限。

pub(crate) const TRAIN: &[(&str, &str)] = &[
    ("current memory usage", "system"),
    ("how much memory is free", "system"),
    ("show cpu usage", "system"),
    ("available system memory", "system"),
    ("check processor load", "system"),
    ("display ram usage", "system"),
    ("how busy is the cpu", "system"),
    ("查看内存占用", "system"),
    ("当前内存用量是多少", "system"),
    ("显示处理器负载", "system"),
    ("还有多少可用内存", "system"),
    ("系统资源使用情况", "system"),
    ("内存使用率多高", "system"),
    ("查询中央处理器占用率", "system"),
    ("list available services", "service"),
    ("which services are registered", "service"),
    ("show the service registry", "service"),
    ("find local services", "service"),
    ("display registered providers", "service"),
    ("what services are installed", "service"),
    ("open the service list", "service"),
    ("列出已注册的服务", "service"),
    ("显示本地服务列表", "service"),
    ("有哪些服务可用", "service"),
    ("查看服务目录", "service"),
    ("查询服务注册信息", "service"),
    ("服务提供方有哪些", "service"),
    ("获取已安装服务清单", "service"),
    ("which tasks are running", "task"),
    ("show task progress", "task"),
    ("list active tasks", "task"),
    ("check the running jobs", "task"),
    ("how far along is my task", "task"),
    ("what tasks are pending", "task"),
    ("show completed tasks", "task"),
    ("任务进度如何", "task"),
    ("查看任务状态", "task"),
    ("显示正在运行的任务", "task"),
    ("查询执行进度", "task"),
    ("哪些任务已完成", "task"),
    ("列出排队中的任务", "task"),
    ("当前任务完成了多少", "task"),
];

#[cfg(test)]
mod tests {
    use super::TRAIN;
    use std::collections::HashSet;

    #[test]
    fn unique_bounded_inquiries() {
        assert!(TRAIN.len() <= 128);
        let mut seen = HashSet::new();
        for &(text, _) in TRAIN {
            assert!(!text.trim().is_empty() && text.len() <= 96);
            assert!(!text.chars().any(char::is_control));
            assert!(seen.insert(text.trim().to_ascii_lowercase()), "{text}");
        }
    }

    #[test]
    fn balanced_labels_and_languages() {
        let mut counts = [[0; 2]; 3];
        for &(text, label) in TRAIN {
            let class = match label {
                "system" => 0,
                "service" => 1,
                "task" => 2,
                _ => panic!("unexpected label {label}"),
            };
            let chinese = text.chars().any(|c| ('一'..='鿿').contains(&c));
            assert!(chinese || text.is_ascii());
            counts[class][usize::from(chinese)] += 1;
        }
        assert_eq!(counts, [[7, 7]; 3]);
    }

    #[test]
    fn excludes_evaluation_prompts() {
        for prompt in [
            "show memory usage",
            "查看任务进度",
            "list registered services",
            "显示内存用量",
            "show running tasks",
            "查看服务列表",
        ] {
            assert!(!TRAIN
                .iter()
                .any(|(text, _)| text.trim().eq_ignore_ascii_case(prompt)));
        }
    }
}
