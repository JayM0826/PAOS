#[derive(Debug, PartialEq)]
struct Snapshot {
    cpu: u64,
    memory: u64,
    storage: u64,
}

fn previous(report: &str) -> Option<Snapshot> {
    let mut fields = report.split(' ');
    let mut metric = |name: &str| fields.next()?.strip_prefix(name)?.parse::<u64>().ok();
    let snapshot = Snapshot {
        cpu: metric("cpu=")?,
        memory: metric("memory_mib=")?,
        storage: metric("storage_mib=")?,
    };
    for name in ["delta_memory_mib=", "delta_storage_mib="] {
        let value = fields.next()?.strip_prefix(name)?;
        if value != "na" {
            value.parse::<i128>().ok()?;
        }
    }
    fields.next().is_none().then_some(snapshot)
}

fn report(now: Snapshot, prior: &str) -> String {
    let Snapshot {
        cpu,
        memory,
        storage,
    } = now;
    // Signed deltas of available quantities. / 计算可用量的有符号差值。
    let (dm, ds) = match previous(prior) {
        Some(old) => (
            (i128::from(memory) - i128::from(old.memory)).to_string(),
            (i128::from(storage) - i128::from(old.storage)).to_string(),
        ),
        None => ("na".to_owned(), "na".to_owned()),
    };
    format!("cpu={cpu} memory_mib={memory} storage_mib={storage} delta_memory_mib={dm} delta_storage_mib={ds}")
}

fn app(input: &paos::Input) -> String {
    assert!(input.files.is_empty(), "unexpected documents");
    let r = input.resources.expect("missing resource snapshot");
    report(
        Snapshot {
            cpu: r.cpu,
            memory: r.mem,
            storage: r.disk,
        },
        &input.prior,
    )
}

paos::export!(app);

#[cfg(test)]
mod tests {
    use super::*;

    fn sample() -> Snapshot {
        Snapshot {
            cpu: 4,
            memory: 750,
            storage: 1024,
        }
    }

    #[test]
    fn reads_only_provided_resource_snapshot_and_prior_report() {
        let input = paos::Input {
            files: vec![],
            resources: Some(paos::Resources {
                cpu: 2,
                mem: 758,
                disk: 1023,
            }),
            prior: report(sample(), ""),
        };
        assert_eq!(
            app(&input),
            "cpu=2 memory_mib=758 storage_mib=1023 delta_memory_mib=8 delta_storage_mib=-1"
        );
    }

    #[test]
    #[should_panic(expected = "missing resource snapshot")]
    fn refuses_missing_snapshot() {
        app(&paos::Input {
            files: vec![],
            resources: None,
            prior: String::new(),
        });
    }

    #[test]
    fn first_snapshot_then_rise_and_fall() {
        let first = report(sample(), "");
        assert_eq!(
            first,
            "cpu=4 memory_mib=750 storage_mib=1024 delta_memory_mib=na delta_storage_mib=na"
        );
        let after = report(
            Snapshot {
                cpu: 2,
                memory: 800,
                storage: 1000,
            },
            &first,
        );
        assert_eq!(
            after,
            "cpu=2 memory_mib=800 storage_mib=1000 delta_memory_mib=50 delta_storage_mib=-24"
        );
        assert_eq!(
            report(sample(), &after),
            "cpu=4 memory_mib=750 storage_mib=1024 delta_memory_mib=-50 delta_storage_mib=24"
        );
    }

    #[test]
    fn missing_or_unrecognized_prior_never_fabricates_zero_change() {
        for prior in [
            "unknown",
            "cpu=2 memory_mib=2 storage_mib=2",
            "cpu=4 memory_mib=1 storage_mib=0 delta_memory_mib=na delta_storage_mib=?",
        ] {
            assert_eq!(report(sample(), prior), report(sample(), ""));
        }
        assert!(report(sample(), &report(sample(), ""))
            .ends_with("delta_memory_mib=0 delta_storage_mib=0"));
    }

    #[test]
    fn large_changes_do_not_wrap() {
        let first = report(
            Snapshot {
                cpu: 1,
                memory: u64::MAX,
                storage: 0,
            },
            "",
        );
        let next = report(
            Snapshot {
                cpu: 1,
                memory: 0,
                storage: u64::MAX,
            },
            &first,
        );
        assert!(next.ends_with(
            "delta_memory_mib=-18446744073709551615 delta_storage_mib=18446744073709551615"
        ));
    }
}
