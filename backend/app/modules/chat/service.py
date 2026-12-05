from fastapi.sse import ServerSentEvent
from langchain_core.messages import HumanMessage, RemoveMessage, ToolMessage, AIMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from .schemas import ChatRequest
from app.core.logging import get_logger
from app.modules.chat_threads.repository import ChatThreadRepository
from ..chat_threads.excpitions import ChatThreadException

logger = get_logger(__name__)


class ChatService:
    def __init__(self,agent:CompiledStateGraph,session:AsyncSession,):
        self.agent=agent
        self.session=session
        self.repository=ChatThreadRepository(session)

    async def chat_stream(self,user_id:int,request:ChatRequest):
        """判断当前thread_id是否属于当前用户"""
        if not await self.repository.required_owner(user_id,request.thread_id):
            raise ChatThreadException()
        """"实现agent流式对话"""
        _input={"messages": [HumanMessage(request.message)]}
        config = {"configurable": {"thread_id": str(request.thread_id)}}
        # 清理上一次中断遗留的脏状态，避免工具响应缺失导致模型接口报 400
        await self._repair_dangling_tool_calls(config)
        try:
            async with await self.agent.astream_events(_input, config, version="v3") as stream:
                async for event in stream:
                    method = event['method']
                    # 判断事件类型，可以是messages、interrupts等等
                    if method == 'messages':
                        data = event['params']['data'][0]
                        if isinstance(data, AIMessage):
                            yield ServerSentEvent(data=data.text, event="message")
                        elif data.get('delta') and data['delta'].get('text'):
                            yield ServerSentEvent(data=data['delta'].get('text'), event="message")
        except Exception as exc:
            logger.exception(
                "chat stream failed",
                user_id=user_id,
                thread_id=str(request.thread_id),
                error_type=type(exc).__name__,
            )
            yield ServerSentEvent(
                data=self._stream_error_message(exc),
                event="message",
            )
        yield ServerSentEvent(data="END", event="done")

    async def _repair_dangling_tool_calls(self, config) -> None:
        """清理上次中断遗留的对话状态。

        当一次对话在模型决定调用工具之后被打断（例如客户端断开连接、进程被杀），
        历史记录里会残留一条带 tool_calls 的 AI 消息，却没有对应的工具执行结果；
        下次在同一会话继续提问时，这段不完整的历史会被再次发给模型，触发
        "assistant message with tool_calls must be followed by tool messages" 的 400 错误。

        这里在每次对话开始前检查并修复：
        1. 删除"声明了工具调用但缺少工具结果"的 AI 消息；
        2. 同时删除因此变成孤儿（没有对应 AI 工具调用）的工具结果消息。
        删除后历史记录恢复完整，模型接口可以正常接收。
        """
        try:
            state = await self.agent.aget_state(config)
        except Exception:
            logger.exception("load agent state failed before repair")
            return
        if not state.values:
            return
        messages = state.values.get("messages") or []
        if not messages:
            return

        # 所有 AI 消息中声明过的工具调用 id
        assistant_tool_call_ids: set[str] = set()
        for msg in messages:
            for tc in getattr(msg, "tool_calls", None) or []:
                tc_id = tc.get("id") if isinstance(tc, dict) else getattr(tc, "id", None)
                if tc_id:
                    assistant_tool_call_ids.add(tc_id)
        # 已有工具执行结果对应的调用 id
        tool_message_ids: set[str] = {
            getattr(m, "tool_call_id", None)
            for m in messages
            if isinstance(m, ToolMessage) and getattr(m, "tool_call_id", None)
        }

        remove_ids: set[str] = set()
        for msg in messages:
            tool_calls = getattr(msg, "tool_calls", None) or []
            if tool_calls:
                msg_tool_call_ids = {
                    tc.get("id") if isinstance(tc, dict) else getattr(tc, "id", None)
                    for tc in tool_calls
                }
                msg_tool_call_ids.discard(None)
                if msg_tool_call_ids and not msg_tool_call_ids.issubset(tool_message_ids):
                    # 该 AI 消息的工具调用缺少响应，删除它及其残留的工具结果
                    if msg.id:
                        remove_ids.add(msg.id)
                    for m in messages:
                        if (
                            isinstance(m, ToolMessage)
                            and getattr(m, "tool_call_id", None) in msg_tool_call_ids
                        ):
                            if m.id:
                                remove_ids.add(m.id)
            elif isinstance(msg, ToolMessage):
                # 没有对应 AI 工具调用的孤儿工具消息，一并删除
                if getattr(msg, "tool_call_id", None) not in assistant_tool_call_ids:
                    if msg.id:
                        remove_ids.add(msg.id)

        if not remove_ids:
            return
        try:
            await self.agent.aupdate_state(
                config,
                {"messages": [RemoveMessage(id=mid) for mid in remove_ids]},
                as_node="model",
            )
            logger.warning(
                "repaired dangling tool_calls state, removed %d messages",
                len(remove_ids),
            )
        except Exception:
            logger.exception("repair dangling tool_calls state failed")

    @staticmethod
    def _stream_error_message(exc: Exception) -> str:
        status_code = getattr(exc, "status_code", None)
        error_text = str(exc).lower()
        if (
            str(status_code) == "401"
            or "authentication fails" in error_text
            or "authentication_error" in error_text
        ):
            return "智能顾问暂时无法连接模型服务，请联系管理员检查模型服务配置。"
        return "智能顾问暂时无法生成回复，请稍后重试。"