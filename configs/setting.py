
chat_model_name = "Qwen/Qwen2.5-72B-Instruct"
api_key = "sk-vatjbqtumqocaapowmmgdftvfbcovnzeymaiiqwdtykmpezk"
base_url = "https://api.siliconflow.cn/v1"

embedding_model_path = "./models/AI-ModelScope/bge-large-zh-v1___5"

# 存储数据库的路径
KB_DIR = "./knowledgebases"
TEMP_KB_DIR = "./temp/knowledgebases"

# 存储文件的路径
FILE_STORAGE_DIR = "./data"
TEMP_FILE_STORAGE_DIR = "./temp/data"

# 知识库信息数据库的路径
SQLALCHEMY_DATABASE = "./db_server/data/"
# 知识库信息数据库的URI
SQLALCHEMY_DATABASE_URI = "sqlite:///./db_server/data/info.db"

# 设置超时
TIME_OUT = 60

# 媒体文件保存路径
MEDIA_DIR = "./temp/medias"

# 记忆存储相关配置
MEMORY_DIR = "./memory"  # 记忆向量存储目录
MEMORY_VECTOR_STORE_PREFIX = "memory_"  # 记忆向量库文件名前缀
MAX_SHORT_TERM_HISTORY = 10  # 短期记忆保留的对话轮数（每轮包含user+assistant两条消息）
MIN_IMPORTANCE_SCORE = 0.3  # 最小重要性评分阈值（低于此值的记忆不进行向量化）
MEMORY_RETRIEVE_TOP_K = 3  # 检索相关记忆时返回的最多数量