"""Synthetic transport only. No PAOS access. / 仅演示模拟传输，不访问 PAOS。"""

from paos_sdk import Client


def demo_transport(request):
    if request == {"op": "task.create", "cap": "file.inspect", "name": "demo"}:
        return {"ok": True, "data": {"id": 1}}
    return {"ok": False, "error": "denied"}


def inspect_document(client):
    created = client.task_create("file.inspect", "demo")
    if not created["ok"]:
        print(created["error"])
        return
    task_id = created["data"]["id"]
    print("task", task_id)
    result = client.task_run(task_id)
    if not result["ok"]:
        print(result["error"])
        return
    print(client.task_receipt(task_id)["ok"])


if __name__ == "__main__":
    inspect_document(Client(demo_transport))
