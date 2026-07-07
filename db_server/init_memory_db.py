"""
初始化对话记忆数据库表
运行此脚本创建 conversation_memory 表
"""
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db_server.base import Base, engine

if __name__ == "__main__":
    # 创建所有表（包括新添加的ConversationMemory表）
    Base.metadata.create_all(engine)
    print("数据库表创建成功！")
    print("已创建的表：")
    for table_name in Base.metadata.tables.keys():
        print(f"  - {table_name}")

