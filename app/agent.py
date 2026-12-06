import os

class SimpleAgent:
    def __init__(self):
        self.mode = "llm" if os.getenv("AGENT_LLM_API_KEY") else "local"
        self.knowledge_base = {
            "高等数学": "高等数学是研究数量、结构、变化以及空间模型等概念的一门学科。",
            "线性代数": "线性代数是数学的一个分支，主要处理向量空间和线性映射",
            "概率论": "概率论是研究随机现象数量规律的数学分支。",
            "计算机": "计算机是现代一种用于高速计算的电子计算机器。",
            "Python": "Python是一种广泛使用的高级编程语言。",
            "人工智能": "人工智能是研究、开发用于模拟、延伸和拓展人的智能的理论、方法、技术及应用系统的一门新的技术科学。",
        }

    def reply(self, message: str) -> str:
        if self.mode == "llm":
            return "【LLM接口占位】W6 接入真实模型"

        for key, value in self.knowledge_base.items():
            if key in message:
                return value
        return "抱歉，我的本地知识库中暂时没有关于这个问题的解释。"