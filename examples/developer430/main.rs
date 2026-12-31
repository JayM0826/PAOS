// One authorized snapshot per call. / 每次只接受一份已授权的快照。
fn app(input: &paos::Input) -> String {
    assert!(input.resources.is_none());
    let [file] = input.files.as_slice() else {
        panic!("expected a single input")
    };
    match include_str!("kind.txt") {
        "network" | "devices" | "process" => {
            format!("{} {}", file.name, file.text.trim())
        }
        _ => format!(
            "{} {} {}",
            file.name,
            file.text.len(),
            file.text.lines().count()
        ),
    }
}

paos::export!(app);
