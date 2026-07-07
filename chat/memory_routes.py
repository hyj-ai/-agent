"""
长期记忆管理API
提供查询、删除、管理对话记忆的功能
"""
from fastapi import APIRouter, Body, HTTPException
from typing import List, Optional
from sqlalchemy.orm import Session

from db_server.base import session
from db_server.conversation_memory_repository import (
    get_memories_by_session,
    get_recent_memories,
    get_important_memories,
    delete_memories_by_session,
    update_memory_importance,
    get_memory_by_id
)
from utils.memory_store import MemoryVectorStore

memory_router = APIRouter(prefix="/memory", tags=["Memory Management"])


@memory_router.get("/session/{session_id}")
async def get_session_memories(
    session_id: str,
    limit: Optional[int] = None,
    min_importance: float = 0.0
):
    """
    获取指定会话的所有记忆
    
    Args:
        session_id: 会话ID
        limit: 返回数量限制
        min_importance: 最小重要性评分
    
    Returns:
        记忆列表
    """
    memories = get_memories_by_session(
        session=session,
        session_id=session_id,
        limit=limit,
        min_importance=min_importance
    )
    
    return {
        "session_id": session_id,
        "count": len(memories),
        "memories": [
            {
                "id": mem.id,
                "role": mem.role,
                "content": mem.content,
                "importance": mem.importance,
                "timestamp": mem.timestamp.isoformat() if mem.timestamp else None,
                "summary": mem.summary
            }
            for mem in memories
        ]
    }


@memory_router.get("/session/{session_id}/recent")
async def get_recent_session_memories(
    session_id: str,
    count: int = 20
):
    """
    获取指定会话的最近记忆
    
    Args:
        session_id: 会话ID
        count: 返回数量
    
    Returns:
        最近的记忆列表
    """
    memories = get_recent_memories(session=session, session_id=session_id, count=count)
    
    return {
        "session_id": session_id,
        "count": len(memories),
        "memories": [
            {
                "id": mem.id,
                "role": mem.role,
                "content": mem.content[:200] + "..." if len(mem.content) > 200 else mem.content,
                "importance": mem.importance,
                "timestamp": mem.timestamp.isoformat() if mem.timestamp else None
            }
            for mem in memories
        ]
    }


@memory_router.get("/session/{session_id}/important")
async def get_important_memories(
    session_id: str,
    min_importance: float = 0.7,
    limit: Optional[int] = None
):
    """
    获取指定会话的重要记忆
    
    Args:
        session_id: 会话ID
        min_importance: 最小重要性评分
        limit: 返回数量限制
    
    Returns:
        重要记忆列表
    """
    memories = get_important_memories(
        session=session,
        session_id=session_id,
        min_importance=min_importance,
        limit=limit
    )
    
    return {
        "session_id": session_id,
        "count": len(memories),
        "memories": [
            {
                "id": mem.id,
                "role": mem.role,
                "content": mem.content,
                "importance": mem.importance,
                "timestamp": mem.timestamp.isoformat() if mem.timestamp else None,
                "summary": mem.summary
            }
            for mem in memories
        ]
    }


@memory_router.post("/session/{session_id}/search")
async def search_memories(
    session_id: str,
    query: str = Body(..., description="搜索查询"),
    top_k: int = Body(5, description="返回数量"),
    min_score: float = Body(0.5, description="最小相似度分数")
):
    """
    语义搜索指定会话的相关记忆
    
    Args:
        session_id: 会话ID
        query: 搜索查询
        top_k: 返回数量
        min_score: 最小相似度分数
    
    Returns:
        相关记忆列表
    """
    try:
        memory_store = MemoryVectorStore(session_id)
        results = memory_store.search_relevant_memories(
            query=query,
            top_k=top_k,
            min_score=min_score
        )
        
        return {
            "session_id": session_id,
            "query": query,
            "count": len(results),
            "memories": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索记忆失败: {str(e)}")


@memory_router.put("/memory/{memory_id}/importance")
async def update_memory_importance_endpoint(
    memory_id: int,
    importance: float = Body(..., description="新的重要性评分（0-1）")
):
    """
    更新记忆的重要性评分
    
    Args:
        memory_id: 记忆ID
        importance: 新的重要性评分（0-1）
    
    Returns:
        更新结果
    """
    if not 0 <= importance <= 1:
        raise HTTPException(status_code=400, detail="重要性评分必须在0-1之间")
    
    success = update_memory_importance(session=session, memory_id=memory_id, importance=importance)
    
    if success:
        return {"message": "重要性评分更新成功", "memory_id": memory_id, "importance": importance}
    else:
        raise HTTPException(status_code=404, detail="记忆不存在")


@memory_router.delete("/session/{session_id}")
async def delete_session_memories(session_id: str):
    """
    删除指定会话的所有记忆（包括数据库和向量库）
    
    Args:
        session_id: 会话ID
    
    Returns:
        删除结果
    """
    # 删除数据库中的记忆
    db_count = delete_memories_by_session(session=session, session_id=session_id)
    
    # 删除向量库中的记忆
    try:
        memory_store = MemoryVectorStore(session_id)
        vector_count = memory_store.get_memory_count()
        memory_store.clear_all_memories()
    except Exception as e:
        print(f"清空向量库失败: {e}")
        vector_count = 0
    
    return {
        "message": "记忆删除成功",
        "session_id": session_id,
        "deleted_from_db": db_count,
        "deleted_from_vector": vector_count
    }


@memory_router.get("/memory/{memory_id}")
async def get_memory(memory_id: int):
    """
    根据ID获取记忆详情
    
    Args:
        memory_id: 记忆ID
    
    Returns:
        记忆详情
    """
    memory = get_memory_by_id(session=session, memory_id=memory_id)
    
    if memory:
        return {
            "id": memory.id,
            "session_id": memory.session_id,
            "role": memory.role,
            "content": memory.content,
            "importance": memory.importance,
            "timestamp": memory.timestamp.isoformat() if memory.timestamp else None,
            "summary": memory.summary
        }
    else:
        raise HTTPException(status_code=404, detail="记忆不存在")

