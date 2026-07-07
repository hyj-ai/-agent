# 长期记忆功能快速开始

## 1. 初始化数据库

首次使用前，需要创建数据库表：

```bash
python db_server/init_memory_db.py
```

## 2. 配置（可选）

如需自定义配置，编辑 `configs/setting.py`：

```python
MAX_SHORT_TERM_HISTORY = 10  # 短期记忆轮数
MIN_IMPORTANCE_SCORE = 0.3   # 向量化阈值
MEMORY_RETRIEVE_TOP_K = 3    # 检索数量
```

## 3. 启动服务

```bash
python app_server.py
```

## 4. 使用方式

长期记忆功能**自动启用**，无需额外配置。只需确保：

- `session_id` 参数正确传递（Gradio前端会自动生成）
- 服务正常运行

## 5. 验证功能

### 测试场景1：基本对话

1. 发送消息："我的名字是张三"
2. 系统自动保存记忆
3. 查看数据库确认已保存

### 测试场景2：跨轮次记忆

1. 第1轮：发送 "我喜欢Python编程" 
2. 第10轮：发送 "我之前说过我喜欢什么？"
3. 系统应能检索到第1轮的记忆并正确回答

### 使用API查询记忆

```bash
# 查询会话记忆
curl http://localhost:6605/memory/session/your_session_id

# 语义搜索
curl -X POST http://localhost:6605/memory/session/your_session_id/search \
  -H "Content-Type: application/json" \
  -d '{"query": "用户偏好", "top_k": 5}'
```

## 常见问题

**Q: 记忆没有被保存？**  
A: 检查 `session_id` 是否正确，确保数据库表已创建。

**Q: 检索不到相关记忆？**  
A: 检查重要性评分是否达到阈值，尝试降低检索的 `min_score` 参数。

**Q: 如何查看存储的记忆？**  
A: 使用 `/memory/session/{session_id}` API 接口查询。

