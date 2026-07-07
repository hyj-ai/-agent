"""
对话记忆存储的数据库操作
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
import json

from db_server.base import ConversationMemory


def save_memory(
    session: Session,
    session_id: str,
    role: str,
    content: str,
    importance: float = 0.5,
    summary: Optional[str] = None,
    metadata: Optional[dict] = None
) -> ConversationMemory:
    """
    保存对话记忆到数据库
    
    Args:
        session: 数据库会话
        session_id: 会话ID
        role: 角色（user/assistant）
        content: 对话内容
        importance: 重要性评分（0-1）
        summary: 摘要（可选）
        metadata: 元数据（可选）
    
    Returns:
        ConversationMemory对象
    """
    memory = ConversationMemory(
        session_id=session_id,
        role=role,
        content=content,
        importance=importance,
        summary=summary,
        extra_metadata=json.dumps(metadata, ensure_ascii=False) if metadata else None,
        timestamp=datetime.now()
    )
    session.add(memory)
    session.commit()
    session.refresh(memory)
    return memory


def get_memories_by_session(
    session: Session,
    session_id: str,
    limit: Optional[int] = None,
    min_importance: float = 0.0
) -> List[ConversationMemory]:
    """
    根据会话ID获取对话记忆
    
    Args:
        session: 数据库会话
        session_id: 会话ID
        limit: 返回数量限制
        min_importance: 最小重要性评分
    
    Returns:
        对话记忆列表
    """
    query = session.query(ConversationMemory).filter(
        ConversationMemory.session_id == session_id,
        ConversationMemory.importance >= min_importance
    ).order_by(desc(ConversationMemory.timestamp))
    
    if limit:
        query = query.limit(limit)
    
    return query.all()


def get_recent_memories(
    session: Session,
    session_id: str,
    count: int = 20
) -> List[ConversationMemory]:
    """
    获取最近的对话记忆（用于短期记忆）
    
    Args:
        session: 数据库会话
        session_id: 会话ID
        count: 返回数量
    
    Returns:
        最近的对话记忆列表
    """
    return session.query(ConversationMemory).filter(
        ConversationMemory.session_id == session_id
    ).order_by(desc(ConversationMemory.timestamp)).limit(count).all()


def get_important_memories(
    session: Session,
    session_id: str,
    min_importance: float = 0.7,
    limit: Optional[int] = None
) -> List[ConversationMemory]:
    """
    获取重要的对话记忆（用于长期记忆）
    
    Args:
        session: 数据库会话
        session_id: 会话ID
        min_importance: 最小重要性评分
        limit: 返回数量限制
    
    Returns:
        重要的对话记忆列表
    """
    query = session.query(ConversationMemory).filter(
        ConversationMemory.session_id == session_id,
        ConversationMemory.importance >= min_importance
    ).order_by(desc(ConversationMemory.timestamp))
    
    if limit:
        query = query.limit(limit)
    
    return query.all()


def update_memory_importance(
    session: Session,
    memory_id: int,
    importance: float
) -> bool:
    """
    更新记忆的重要性评分
    
    Args:
        session: 数据库会话
        memory_id: 记忆ID
        importance: 新的重要性评分
    
    Returns:
        是否更新成功
    """
    memory = session.query(ConversationMemory).filter(
        ConversationMemory.id == memory_id
    ).first()
    
    if memory:
        memory.importance = importance
        session.commit()
        return True
    return False


def delete_memories_by_session(session: Session, session_id: str) -> int:
    """
    删除指定会话的所有记忆
    
    Args:
        session: 数据库会话
        session_id: 会话ID
    
    Returns:
        删除的记录数
    """
    count = session.query(ConversationMemory).filter(
        ConversationMemory.session_id == session_id
    ).delete()
    session.commit()
    return count


def get_memory_by_id(session: Session, memory_id: int) -> Optional[ConversationMemory]:
    """
    根据ID获取记忆
    
    Args:
        session: 数据库会话
        memory_id: 记忆ID
    
    Returns:
        ConversationMemory对象或None
    """
    return session.query(ConversationMemory).filter(
        ConversationMemory.id == memory_id
    ).first()

