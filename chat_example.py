"""验证 OpenAI 兼容的文本对话请求。默认离线运行。"""

import argparse
import getpass
import http.client
import json
from urllib.parse import urlsplit


ALLOWED_HOST = "vectorengine.online"


def chat_path(base_url):
    url = urlsplit(base_url)
    if (
        url.scheme != "https"
        or url.netloc.lower() not in {ALLOWED_HOST, f"{ALLOWED_HOST}:443"}
        or "?" in base_url
        or "#" in base_url
    ):
        raise ValueError(f"请填写主机为 {ALLOWED_HOST} 的 HTTPS 基础地址，去掉查询参数和片段。")
    prefix = url.path.rstrip("/")
    if prefix.endswith("/chat/completions"):
        raise ValueError("请填写基础地址，移除末尾的 /chat/completions。")
    return prefix + "/chat/completions"


def request_body(model):
    if not model.strip():
        raise ValueError("请填写当前账户实际可用的模型 ID。")
    return json.dumps({
        "model": model.strip(),
        "messages": [{"role": "user", "content": "请只回复 OK。"}],
    }, ensure_ascii=False).encode("utf-8")


def reply_text(raw):
    try:
        value = json.loads(raw)["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError("响应不符合预期的 Chat Completions 文本结构。") from exc
    if not isinstance(value, str) or not value.strip():
        raise ValueError("这次响应没有可展示的文本。")
    return value


def live_request(path, payload, key):
    connection = http.client.HTTPSConnection(ALLOWED_HOST, timeout=30)
    try:
        connection.request("POST", path, body=payload, headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        })
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise ValueError(f"服务端返回 HTTP {response.status}，请对照后台记录排查。")
        return reply_text(response.read(1024 * 1024))
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="发送一次可能计费的真实请求")
    parser.add_argument("--base-url", help="控制台给出的基础地址，包括它标明的路径前缀")
    parser.add_argument("--model", help="当前账户实际可用的对话模型 ID")
    args = parser.parse_args()
    if args.live and not (args.base_url and args.model):
        parser.error("实发必须同时指定 --base-url 和 --model。")

    path = chat_path(args.base_url or f"https://{ALLOWED_HOST}/example-prefix")
    payload = request_body(args.model or "offline-example")
    if not args.live:
        print(f"[离线演练] POST {path}")
        print(payload.decode("utf-8"))
        sample = b'{"choices":[{"message":{"role":"assistant","content":"OK"}}]}'
        print("本地样例响应：", reply_text(sample))
        return

    print(f"将向 https://{ALLOWED_HOST}{path} 发送一次可能计费的 API 请求。")
    key = getpass.getpass("在本机输入站内 API Key（输入隐藏）：").strip()
    if not key:
        raise ValueError("未输入 Key。")
    if not all(33 <= ord(char) <= 126 for char in key):
        raise ValueError("Key 中有空格、控制字符或非 ASCII 字符，请重新复制。")
    print(live_request(path, payload, key))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, http.client.HTTPException) as error:
        # 网络错误仅展示类别；接口内容、凭据和请求头不进入诊断输出。
        message = str(error) if type(error) is ValueError else type(error).__name__
        raise SystemExit("运行失败：" + message)
