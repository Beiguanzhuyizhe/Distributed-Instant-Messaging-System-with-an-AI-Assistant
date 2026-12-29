# 代码结构与消息流程

## 从界面到存储

| 位置 | 职责 |
| --- | --- |
| `client/main.py`、`client/cli.py` | 选择启动模式，解析命令并显示结果 |
| `client/gui.py`、`client/web_bridge.py` | 创建桌面窗口，把 JS 操作转给 Python，并把回调推送到窗口 |
| `client/demo.py` | 三角色演示、同步标记、演示专用桥接操作 |
| `client/outgoing_messages.py` | 管理私聊和群聊文本的待确认表、回执状态、编号回写 |
| `client/message_handler.py`、`client/connection.py` | 组装请求、收发消息、分派回调和重连 |
| `shared/protocol.py` | 12 字节帧头、JSON、字节流解析、序号和连接封装。两端的 `protocol.py` 保留原有导入路径 |
| `server/tcp_server.py` | 连接管理、消息分发和响应。关闭服务时停止监听，释放写端并等待客户端清理结束 |
| `server/message_router.py`、`server/message_history.py` | 内容审核、投递、SQLite 持久化、查询和撤回 |
| `server/ai_chat.py`、`server/ai_service.py` | 前者组织会话与历史，后者适配模型 HTTP 接口 |
| `client/message_store.py` | 按用户读写本地 JSON。发送回执优先匹配最近一次使用的临时编号 |

## 一条群消息如何确认

1. 命令行或窗口提交正文和群号。发送逻辑生成本地消息号和请求序号，保存待确认记录，先显示这条消息，再登记序号并写入 TCP。
2. 服务器检查群成员资格，审核正文并在 SQLite 保存带 UUID 的消息。向其他成员投递，向发送者返回同序号的 ACK。
3. 客户端用请求序号找到原消息，把 UUID 写回历史并更新原气泡。拒绝回执保留原会话。断线或写失败时，没有确认的消息记为 `unconfirmed`，不自动重发。

私聊的 `delivered` 代表实时投递，`stored` 代表服务端保存。群聊 `sent` 表示路由处理完成。这些状态都不代表已读。文件传输与 AI 请求各自维护上下文。

## 网页加载与事件

页面按 [index.html](client/webui/index.html) 的顺序加载普通脚本。`chat-routing.js` 判断会话归属和消息等价性，`chat-state.js` 处理消息、历史、回执、撤回和未读，`chat.js` 负责订阅、交互及布局。角标只在合并后新增消息且符合未读条件时增加。

[启动和测试](README.md) · [设计说明](docs/design.md) · [协议](docs/protocol.md) · [验证记录](docs/test_report.md)
