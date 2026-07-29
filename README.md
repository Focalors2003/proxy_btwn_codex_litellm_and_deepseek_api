# codex → litellm → DeepSeek 代理

一个位于 litellm 和 DeepSeek API 之间的 Flask 代理，用于重排消息格式以满足 DeepSeek 的要求。
该代理，是为了解决codex在通过litellm使用DeepSeek模型时，产生以下报错信息：

```json
{"error":{"message":"litellm.BadRequestError: DeepseekException - {\"error\":{\"message\":\"An assistant message with 'tool_calls' must be followed
by tool messages responding to each 'tool_call_id'. (insufficient tool messages following tool_calls message)\",\"type\":\"invalid_request_error\",
\"param\":null,\"code\":\"invalid_request_error\"}}. Received Model Group=deepseek-v4-flash\nAvailable Model Group
Fallbacks=None","type":null,"param":null,"code":"400"}}

```

## 为什么需要这个代理？

首先，在使用codex最新版本时，codex只支持/responses类型的endpoint，而不支持/chat/completions类型的endpoint。
而DeepSeek模型只支持/chat/completions类型的endpoint，所以需要使用litellm代理。
然而，直接使用litellm 以 OpenAI 格式发送消息，但 DeepSeek 有更严格的要求：

- 带有 `tool_calls` 的 `{"role": "assistant", ...}` 消息必须**紧跟在**对应的 `{"role": "tool", ...}` 消息之前。
- litellm 可能会连续发送多条 `assistant` 消息（有的带 `tool_calls`，有的不带），这会破坏 DeepSeek 期望的顺序。

该代理在转发到 DeepSeek 之前修复消息顺序。

## 整体架构
codex → litellm → 本代理 → DeepSeek API
其中：
codex的配置文件.codex/config.toml 中，指向litellm代理，以下作为参考：

```toml
model_provider = "deepseek"
model = "deepseek-v4-flash"

[model_providers.deepseek]
name = "DeepSeek"
base_url = "http://localhost:your-litellm-port-number"
env_key = "LITELLM_MASTER_KEY"
wire_api = "responses"
```

litellm的配置文件config.yaml 中，指向本代理，以下作为参考：
```yaml
model_list:
  - model_name: deepseek-v4-flash
    litellm_params:
      model: deepseek/deepseek-v4-flash
      api_base: http://127.0.0.1:4010 # 指向本代理
      api_key: sk-your-deepseek-api-key
      supports_function_calling: true  
      extra_body:
         thinking: {type: disabled}  # 禁用思考状态，避免报错
      supports_parallel_function_calling: false # 禁用并行工具调用，避免tool_calls_id不匹配的问题

litellm_settings:
  modify_params: false
  set_verbose: true
  responses_api: true
  master_key: ${LITELLM_MASTER_KEY}

general_settings:
  disable_database_usage: true  # 建议禁用数据库使用，减少环境依赖
  disable_spend_tracking: true
  disable_usage_tracking: true
```


## 工作原理

1. **接收** litellm 发往 `/chat/completions` 的请求
2. **重排** 消息顺序：
   - 将所有带 `tool_calls` 的 `assistant` 消息合并为一条 `assistant` 消息
   - 将不带 `tool_calls` 的 `assistant` 消息放在带 `tool_calls` 的消息之前
   - 保持 `tool` 消息的原始顺序
3. **转发** 重排后的请求到 DeepSeek API
4. **返回** DeepSeek 的响应给 litellm

## 使用方法

```bash
python litellm_2_ds.py
```

代理启动在 `http://127.0.0.1:4010`。
当然也可以使用service以服务的方式启动此程序

### codex 与 litellm 配置
参考“整体架构”章节

## 文件说明

| 文件 | 说明 |
|------|------|
| `litellm_2_ds.py` | 主代理服务器 |
| `README.md` | 本文件 |
