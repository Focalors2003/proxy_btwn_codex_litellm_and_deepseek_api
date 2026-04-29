import requests
import flask
import json

your_port = 4010

api_url = "https://api.deepseek.com/v1/chat/completions"

app = flask.Flask("litellm to deepseek")

def print_full_request(url, headers, body):
    print("\n=====START=====")
    print(f"Request url: {url}")
    print(f"Request headers: {headers}")
    print(f"\nRequest body: {body}")
    print("=====END=====\n")

def proxy_full_request(url, headers, body):
    try:
        print(f"\nStart Proxy {url}\n")
        response = requests.post(
            url,
            headers=dict(headers),
            json=body,
            stream=True
        )
        print(f"Proxy {url} End with status {response.status_code}\n")
        return flask.Response(
            response=response.iter_content(chunk_size=4096),
            status=response.status_code,
            headers=dict(response.headers)
        )
    except Exception as e:
        print(f"Proxy {url} Error: {repr(e)}")
        return flask.Response(f"Proxy {url} Error: {repr(e)}", status=500)

def turn_header(request):
    headers = dict(request.headers)
    body = dict(request.json)
    body_length = len(json.dumps(body))
    headers["Content-Length"] = f"{body_length}"
    headers["Host"] = "api.deepseek.com"
    return headers

def merge_messages(messages):
    '''
    DeepSeek requires that {"role": "assistant", ...} messages right come before and next by their
    corresponding {"role": "tool", ...} messages.
    Fix:
    1. Merge all assistant messages with tool_calls into a single assistant message.
    2. Place assistant messages without tool_calls before the one with tool_calls.
    3. Set supports_parallel_function_calling: false in litellm model config.
    '''
    system_contents = [msg["content"] for msg in messages if msg.get("role") == "system"]
    other_messages = [msg for msg in messages if msg.get("role") not in ["system", "assistant", "tool"]]
    assistant_messages = [msg for msg in messages if msg.get("role") == "assistant"]
    tool_messages = [msg for msg in messages if msg.get("role") == "tool"]

    assistant_messages_without_tool_calls = [msg for msg in assistant_messages if not msg.get("tool_calls")]
    assistant_messages_with_tool_calls = [msg for msg in assistant_messages if msg.get("tool_calls")]
    assistant_tool_call_units = [item for item in assistant_messages_with_tool_calls for item in item["tool_calls"]]

    new_messages = [{"role": "system", "content": "\n\n".join(system_contents)}] + other_messages + assistant_messages_without_tool_calls

    new_assistant_messages_with_tool_calls = {}
    if assistant_messages_with_tool_calls:
        new_assistant_messages_with_tool_calls["role"] = "assistant"
        new_assistant_messages_with_tool_calls["tool_calls"] = assistant_tool_call_units
        new_messages.append(new_assistant_messages_with_tool_calls)

    if tool_messages:
        new_messages.extend(tool_messages)
    
    return new_messages

def merge_body(body):
    if "messages" in body:
        messages = body["messages"]
        new_messages = merge_messages(messages)
        body["messages"] = new_messages
    return body

@app.route("/chat/completions", methods=["POST"])
def from_litellm_to_deepseek():
    print("\nfrom_litellm_to_deepseek")
    request = flask.request
    new_headers = turn_header(request)
    new_body = merge_body(request.json)
    print_full_request(request.url, new_headers, new_body)
    return proxy_full_request(api_url, new_headers, new_body)

if __name__ == "__main__":
    print(f"Starting litellm → deepseek proxy on port {your_port}")
    app.run(debug=False, host="127.0.0.1", port=your_port)
