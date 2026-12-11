use paos_types::{Code, Result};
use serde_json::Value;

const TEMPLATE: &str = include_str!("../../../applications/task-center/index.html");

pub fn render(mut page: Value) -> Result<String> {
    for run in page["runs"].as_array_mut().ok_or(Code::Internal)? {
        if let Some(cursor) = run["next_cursor"].as_i64() {
            run["next_cursor"] = Value::String(cursor.to_string());
        }
        for event in run["events"].as_array_mut().ok_or(Code::Internal)? {
            for key in ["seq", "timestamp"] {
                event[key] = Value::String(event[key].as_i64().ok_or(Code::Internal)?.to_string());
            }
        }
    }
    let encoded = serde_json::to_string(&page).map_err(|_| Code::Internal)?;
    // The HTML parser recognizes a script closing tag even inside a JSON string.
    Ok(TEMPLATE.replacen("/*__PAOS_DATA__*/", &encoded.replace('<', "\\u003c"), 1))
}
