# 长期记忆存储系统使用说明

## 概述

长期记忆存储系统为Agent对话系统提供了持久化的记忆能力，解决了对话轮次过多导致早期信息遗忘的问题。系统采用**分层记忆架构**：

- **短期记忆**：保留最近N轮对话（默认10轮），用于维持对话的连贯性
- **长期记忆**：使用向量数据库（FAISS）存储重要对话内容，支持语义检索，用于跨轮次的信息召回

## 核心功能

### 1. 自动记忆存储
- 每次对话的用户输入和助手回复都会自动保存到数据库
- 根据内容自动计算重要性评分（0-1）
- 重要性评分高于阈值的记忆会被向量化存储

### 2. 智能记忆检索
- 基于语义相似度检索相关历史记忆
- 检索到的记忆会自动注入到当前对话的上下文中
- 避免重复包含已在短期记忆中的内容

### 3. 记忆管理
- 提供API接口查询、更新、删除记忆
- 支持按重要性、时间等条件筛选记忆
- 支持语义搜索历史对话

## 系统架构

```
用户输入
    ↓
保存用户记忆到数据库 + 向量库
    ↓
检索相关长期记忆（语义搜索）
    ↓
构建上下文（长期记忆 + 短期记忆）
    ↓
Agent处理并生成回复
    ↓
保存助手回复到数据库 + 向量库
```

## 配置说明

在 `configs/setting.py` 中可配置以下参数：

```python
MEMORY_DIR = "./memory"  # 记忆向量存储目录
MAX_SHORT_TERM_HISTORY = 10  # 短期记忆保留的对话轮数
MIN_IMPORTANCE_SCORE = 0.3  # 最小重要性评分阈值
MEMORY_RETRIEVE_TOP_K = 3  # 检索相关记忆时返回的最多数量
```

## 数据库初始化

首次使用需要初始化数据库表：

```bash
python db_server/init_memory_db.py
```

这会创建 `conversation_memory` 表，用于存储对话记忆。

## API接口

### 记忆查询接口

#### 1. 获取会话的所有记忆
```
GET /memory/session/{session_id}?limit=50&min_importance=0.5
```

#### 2. 获取会话的最近记忆
```
GET /memory/session/{session_id}/recent?count=20
```

#### 3. 获取会话的重要记忆
```
GET /memory/session/{session_id}/important?min_importance=0.7&limit=10
```

#### 4. 语义搜索记忆
```
POST /memory/session/{session_id}/search
Body: {
    "query": "用户偏好的查询文本",
    "top_k": 5,
    "min_score": 0.5
}
```

### 记忆管理接口

#### 5. 更新记忆重要性
```
PUT /memory/memory/{memory_id}/importance
Body: {
    "importance": 0.8
}
```

#### 6. 删除会话的所有记忆
```
DELETE /memory/session/{session_id}
```

#### 7. 获取单个记忆详情
```
GET /memory/memory/{memory_id}
```

## 重要性评分机制

系统会自动计算对话内容的重要性评分，评分规则：

1. **基础分数**：0.5
2. **角色加成**：用户问题 +0.1
3. **长度加成**：
   - 50-500字符：+0.1
   - 500+字符：+0.2
4. **关键词加成**：包含"重要"、"记住"、"偏好"等关键词：+0.2

最终分数范围：0.0 - 1.0

只有重要性评分 >= `MIN_IMPORTANCE_SCORE`（默认0.3）的记忆才会被向量化存储。

## 使用示例

### 示例1：基本对话流程

1. 用户输入："我喜欢Python编程"
2. 系统自动保存用户记忆（重要性评分：0.6）
3. 系统检索相关长期记忆（如果有）
4. Agent生成回复
5. 系统保存助手回复（重要性评分：0.5）

### 示例2：跨轮次记忆召回

**第1轮对话：**
- 用户："我的名字是张三，我喜欢Python"
- 系统保存（重要性：0.8，向量化存储）

**第10轮对话：**
- 用户："我之前说过我喜欢什么编程语言？"
- 系统检索相关记忆，找到第1轮的记忆
- 上下文包含：`=== 相关历史记忆 ===\n[记忆1] user: 我的名字是张三，我喜欢Python`
- Agent能正确回答："您之前说过喜欢Python编程"

### 示例3：管理记忆

```python
import requests

# 查询会话记忆
response = requests.get("http://localhost:6605/memory/session/your_session_id")
memories = response.json()

# 语义搜索
response = requests.post(
    "http://localhost:6605/memory/session/your_session_id/search",
    json={"query": "用户偏好", "top_k": 5}
)
results = response.json()

# 更新重要性
requests.put(
    "http://localhost:6605/memory/memory/123/importance",
    json={"importance": 0.9}
)
```

## 技术实现

### 数据库模型

```python
class ConversationMemory:
    id: int  # 主键
    session_id: str  # 会话ID
    role: str  # 角色：user/assistant
    content: Text  # 对话内容
    timestamp: DateTime  # 时间戳
    importance: Float  # 重要性评分
    summary: Text  # 摘要（可选）
    metadata: Text  # 元数据（JSON格式）
```

### 向量存储

- 使用 **FAISS** 向量数据库存储记忆
- 使用 **BGE-large-zh-v1.5** 嵌入模型进行向量化
- 每个会话有独立的向量库文件：`memory/memory_{session_id}.faiss`

### 检索机制

1. 用户查询时，对查询文本进行向量化
2. 在对应会话的向量库中进行相似度搜索
3. 返回相似度高于阈值的Top-K个记忆
4. 过滤掉已在短期记忆中的重复内容

## 注意事项

1. **Session ID 必须提供**：如果 `session_id` 为空，记忆功能将不会工作
2. **向量库文件**：每个会话的向量库文件存储在 `./memory/` 目录下
3. **性能考虑**：大量记忆时，检索性能可能下降，建议定期清理旧记忆
4. **存储空间**：向量库和数据库会占用磁盘空间，需要定期维护

## 故障排查

### 问题1：记忆没有被保存
- 检查 `session_id` 是否正确传递
- 检查数据库表是否已创建
- 查看控制台错误日志

### 问题2：检索不到相关记忆
- 检查向量库文件是否存在
- 检查重要性评分是否达到阈值
- 尝试降低 `min_score` 参数

### 问题3：数据库错误
- 运行 `python db_server/init_memory_db.py` 重新初始化
- 检查数据库文件权限
- 查看SQLAlchemy日志

## 未来改进方向

1. **对话摘要**：对早期对话进行摘要压缩，减少存储空间
2. **记忆重要性动态调整**：根据用户反馈调整重要性评分
3. **记忆过期机制**：自动清理过期的低重要性记忆
4. **记忆分类**：按主题、类型对记忆进行分类管理
5. **多模态记忆**：支持图片、文件等多媒体记忆

