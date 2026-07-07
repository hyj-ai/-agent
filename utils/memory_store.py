"""
长期记忆向量化存储和检索模块
使用FAISS向量数据库存储对话记忆，支持语义检索
"""
import os
import json
from typing import List, Optional, Dict
from datetime import datetime

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain.embeddings.base import Embeddings

from configs.setting import (
    MEMORY_DIR, 
    MEMORY_VECTOR_STORE_PREFIX,
    MIN_IMPORTANCE_SCORE,
    MEMORY_RETRIEVE_TOP_K,
    api_key,
    base_url
)


class CustomEmbeddingModel(Embeddings):
    """自定义嵌入模型，使用硅基流动API"""
    def __init__(self, model, model_name):
        self.model = model
        self.model_name = model_name

    def embed_documents(self, texts):
        return [self.model.client.create(model=self.model_name, input=text).data[0].embedding for text in texts]

    def embed_query(self, text):
        return self.model.client.create(model=self.model_name, input=text).data[0].embedding


# 初始化嵌入模型
_embedding = OpenAIEmbeddings(
    api_key=api_key,
    base_url=base_url,
)
_embedding_model = CustomEmbeddingModel(_embedding, "BAAI/bge-large-zh-v1.5")

# 确保记忆存储目录存在
if not os.path.exists(MEMORY_DIR):
    os.makedirs(MEMORY_DIR)


class MemoryVectorStore:
    """对话记忆向量存储管理器"""
    
    def __init__(self, session_id: str):
        """
        初始化记忆向量存储
        
        Args:
            session_id: 会话ID
        """
        self.session_id = session_id
        self.memory_path = os.path.join(MEMORY_DIR, f"{MEMORY_VECTOR_STORE_PREFIX}{session_id}.faiss")
        self.vector_store: Optional[FAISS] = None
        self._load_or_create_store()
    
    def _load_or_create_store(self):
        """加载或创建向量存储"""
        if os.path.exists(self.memory_path):
            try:
                self.vector_store = FAISS.load_local(
                    self.memory_path,
                    _embedding_model,
                    allow_dangerous_deserialization=True
                )
            except Exception as e:
                print(f"加载记忆向量库失败: {e}，将创建新的向量库")
                self.vector_store = None
        
        if self.vector_store is None:
            # 创建空的向量存储
            doc = Document(page_content="init", metadata={"session_id": self.session_id})
            self.vector_store = FAISS.from_documents([doc], _embedding_model, normalize_L2=True)
            # 删除初始化文档
            ids = list(self.vector_store.docstore._dict.keys())
            if ids:
                self.vector_store.delete(ids)
            self._save()
    
    def _save(self):
        """保存向量存储到磁盘"""
        try:
            self.vector_store.save_local(self.memory_path)
        except Exception as e:
            print(f"保存记忆向量库失败: {e}")
    
    def add_memory(
        self,
        content: str,
        role: str,
        memory_id: int,
        importance: float = 0.5,
        timestamp: Optional[datetime] = None
    ):
        """
        添加记忆到向量存储
        
        Args:
            content: 对话内容
            role: 角色（user/assistant）
            memory_id: 数据库中的记忆ID
            importance: 重要性评分
            timestamp: 时间戳
        """
        if importance < MIN_IMPORTANCE_SCORE:
            # 重要性太低，不进行向量化存储
            return
        
        # 创建文档，包含元数据
        metadata = {
            "session_id": self.session_id,
            "role": role,
            "memory_id": memory_id,
            "importance": importance,
            "timestamp": timestamp.isoformat() if timestamp else datetime.now().isoformat()
        }
        
        doc = Document(page_content=content, metadata=metadata)
        
        try:
            self.vector_store.add_documents([doc])
            self._save()
        except Exception as e:
            print(f"添加记忆到向量库失败: {e}")
    
    def search_relevant_memories(
        self,
        query: str,
        top_k: int = MEMORY_RETRIEVE_TOP_K,
        min_score: float = 0.5
    ) -> List[Dict]:
        """
        语义检索相关记忆
        
        Args:
            query: 查询文本
            top_k: 返回的最多数量
            min_score: 最小相似度分数
        
        Returns:
            相关记忆列表，每个记忆包含content和metadata
        """
        try:
            # 使用相似度搜索
            docs_with_scores = self.vector_store.similarity_search_with_score(query, k=top_k)
            
            results = []
            for doc, score in docs_with_scores:
                # score越小越相似（FAISS返回的是距离，不是相似度）
                # 转换为相似度分数（1 - 归一化距离）
                similarity = 1.0 / (1.0 + score)  # 简单的相似度转换
                
                if similarity >= min_score:
                    results.append({
                        "content": doc.page_content,
                        "role": doc.metadata.get("role", "unknown"),
                        "memory_id": doc.metadata.get("memory_id"),
                        "importance": doc.metadata.get("importance", 0.5),
                        "timestamp": doc.metadata.get("timestamp"),
                        "similarity": similarity
                    })
            
            return results
        except Exception as e:
            print(f"检索记忆失败: {e}")
            return []
    
    def delete_memory_by_id(self, memory_id: int):
        """
        根据记忆ID删除向量存储中的记忆
        
        Args:
            memory_id: 记忆ID
        """
        try:
            # 获取所有文档
            docs = list(self.vector_store.docstore._dict.values())
            ids_to_delete = []
            
            for doc_id, doc in self.vector_store.docstore._dict.items():
                if doc.metadata.get("memory_id") == memory_id:
                    ids_to_delete.append(doc_id)
            
            if ids_to_delete:
                self.vector_store.delete(ids_to_delete)
                self._save()
        except Exception as e:
            print(f"删除记忆失败: {e}")
    
    def clear_all_memories(self):
        """清空该会话的所有记忆向量"""
        try:
            ids = list(self.vector_store.docstore._dict.keys())
            if ids:
                self.vector_store.delete(ids)
            self._save()
        except Exception as e:
            print(f"清空记忆失败: {e}")
    
    def get_memory_count(self) -> int:
        """获取当前向量存储中的记忆数量"""
        try:
            return len(self.vector_store.docstore._dict)
        except:
            return 0


def calculate_importance_score(content: str, role: str) -> float:
    """
    计算对话内容的重要性评分
    
    Args:
        content: 对话内容
        role: 角色（user/assistant）
    
    Returns:
        重要性评分（0-1）
    """
    score = 0.5  # 基础分数
    
    # 用户问题通常比回答更重要
    if role == "user":
        score += 0.1
    
    # 根据内容长度调整（过短可能是简单回复，过长可能包含重要信息）
    content_len = len(content)
    if 50 <= content_len <= 500:
        score += 0.1
    elif content_len > 500:
        score += 0.2
    
    # 检查是否包含关键词（可以根据实际需求扩展）
    important_keywords = ["重要", "记住", "偏好", "喜欢", "不喜欢", "需求", "要求", "习惯"]
    if any(keyword in content for keyword in important_keywords):
        score += 0.2
    
    # 限制在0-1之间
    return min(max(score, 0.0), 1.0)

