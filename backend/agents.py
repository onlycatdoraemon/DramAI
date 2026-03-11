import json
import yaml
import os
import hashlib
import pickle
import requests
from pathlib import Path
from flask import current_app
import re
# LangChain 导入
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.globals import set_llm_cache
from langchain_community.cache import SQLiteCache
# LangChain 支持 response_format 的类
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate


class AgentManager:
    # 缓存文件路径
    CACHE_DIR = Path(__file__).parent / 'instance' / 'cache'
    CACHE_FILE = CACHE_DIR / 'langchain_cache.db'
    
    def __init__(self, user_settings=None):
        self.settings = user_settings or self._load_default_settings()
        self.client = None
        self.llm = None
        self.llm_json = None  # 专门用于 JSON 响应的 LLM（带 response_format）
        self._ensure_cache_dir()
        self.initialize_clients()

    def _ensure_cache_dir(self):
        """确保缓存目录存在"""
        self.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _load_default_settings(self):
        """从 config.yaml 加载默认设置"""
        config_path = os.path.join(current_app.root_path, 'config.yaml')
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        return {
            'api': {
                'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
                'api_key': '',
                'model': 'qwen3-max',
                'temperature': 0.7,
                'max_tokens': 2000
            },
            'prompts': {
                'memory_extraction': {
                    'basic': """请从对话中提取关键记忆点，以纯 JSON 格式返回，不需要 Markdown 代码块。
                    格式示例：{"memories": ["记忆点 1", "记忆点 2"]}
                    提取原则：
                    1. 提取人物特征、关系发展、重要事件
                    2. 保持简洁，每条记忆点 15-25 字
                    3. 使用陈述句，避免评价性语言
                    4. 按时间顺序或重要性排序""",
                    'detailed': """请从对话中提取详细的记忆信息，以 JSON 格式返回：
                    {
                        "summary": "对话的简短总结（50 字以内）",
                        "characters": [
                            {"name": "人物名", "traits": ["特征 1", "特征 2"], "role": "角色"}
                        ],
                        "key_events": [
                            {"event": "事件描述", "significance": "重要性"}
                        ],
                        "relationships": [
                            {"relation": "关系描述", "development": "发展变化"}
                        ],
                        "memories": ["核心记忆点 1", "核心记忆点 2"]
                    }

                    提取要求：
                    1. 总结要简洁准确，抓住对话核心
                    2. 人物特征要具体，避免笼统描述
                    3. 事件重要性要明确说明
                    4. 关系发展要体现变化过程
                    5. 记忆点要突出重点，避免冗余"""
                }
            }
        }

    def _clean_llm_response(self, response_text):
        """
        清理 LLM 响应，移除 Markdown 代码块

        Args:
            response_text (str): 原始响应文本

        Returns:
            str: 清理后的文本
        """
        patterns = [
            r'```json\s*(.*?)\s*```',
            r'```\s*(.*?)\s*```',
            r'~~~json\s*(.*?)\s*~~~',
            r'~~~\s*(.*?)\s*~~~',
        ]

        for pattern in patterns:
            match = re.search(pattern, response_text, re.DOTALL)
            if match:
                return match.group(1).strip()

        return response_text.strip()

    def _safe_parse_json(self, json_text):
        """安全解析 JSON，支持多种异常处理"""
        try:
            import yaml
            return yaml.safe_load(json_text)
        except Exception as e1:
            try:
                fixed_json = self._fix_json_format(json_text)
                return json.loads(fixed_json)
            except Exception as e2:
                print(f"JSON 解析失败：{e1}, 修复后：{e2}")
                print(f"原始文本：{json_text[:200]}...")
                return {"memories": []}

    def _fix_json_format(self, json_text):
        """尝试修复常见的 JSON 格式问题"""
        try:
            json_text = json_text.lstrip('\ufeff')
            start = json_text.find('{')
            end = json_text.rfind('}')

            if start != -1 and end != -1 and end > start:
                json_text = json_text[start:end + 1]

            json_text = re.sub(r'(\w+):', r'"\1":', json_text)
            json_text = re.sub(r',\s*}', '}', json_text)
            json_text = re.sub(r',\s*]', ']', json_text)

            def fix_string_quotes(match):
                value = match.group(1)
                if not (value.startswith('"') and value.endswith('"')):
                    value = value.replace('"', '\\"')
                    return f'"{value}"'
                return value

            json_text = re.sub(r':\s*([^,\]}]+)(?=\s*[,}\]])',
                               lambda m: f': {fix_string_quotes(m)}', json_text)

            return json_text
        except Exception as e:
            print(f"修复 JSON 格式时出错：{e}")
            return '{"memories": []}'

    def initialize_clients(self):
        """初始化 LangChain LLM 客户端，使用 SQLite 缓存"""
        api_config = self.settings.get('api', {})
        
        # 设置 LangChain 缓存 - 使用 SQLite 缓存
        set_llm_cache(SQLiteCache(database_path=str(self.CACHE_FILE)))
        
        # 创建 LangChain ChatOpenAI 客户端（普通调用，使用缓存）
        self.llm = ChatOpenAI(
            model=api_config.get('model', 'qwen3-max'),
            temperature=api_config.get('temperature', 0.7),
            max_tokens=api_config.get('max_tokens', 2000),
            openai_api_key=api_config.get('api_key', ''),
            base_url=api_config.get('base_url', ''),
            # 启用缓存
            cache=True
        )
        
        # 创建带 response_format 的 LLM 客户端（用于 JSON 响应，也使用缓存）
        # 注意：LangChain 的 ChatOpenAI 支持 model_kwargs 传递额外参数
        self.llm_json = ChatOpenAI(
            model=api_config.get('model', 'qwen3-max'),
            temperature=api_config.get('temperature', 0.3),
            max_tokens=api_config.get('max_tokens', 1500),
            openai_api_key=api_config.get('api_key', ''),
            base_url=api_config.get('base_url', ''),
            # 启用缓存
            cache=True,
            # 通过 model_kwargs 传递 response_format
            model_kwargs={"response_format": {"type": "json_object"}}
        )
        
        # 保留原始 client 用于需要特殊参数的场景
        from openai import OpenAI
        self.client = OpenAI(
            api_key=api_config.get('api_key', ''),
            base_url=api_config.get('base_url', '')
        )

    def _generate_cache_key(self, model: str, messages: list, temperature: float) -> str:
        """生成缓存键"""
        cache_data = {
            'model': model,
            'messages': messages,
            'temperature': temperature
        }
        cache_str = json.dumps(cache_data, sort_keys=True)
        return hashlib.md5(cache_str.encode()).hexdigest()

    def _call_llm_with_json_format(self, messages: list, temperature: float = 0.3, max_tokens: int = 1500, response_format: str = None):
        """
        调用 LLM，支持 JSON 格式响应（使用 LangChain 缓存）
        
        Args:
            messages: 消息列表
            temperature: 温度
            max_tokens: 最大 token 数
            response_format: 响应格式，如果为 'json' 则指定 JSON 格式
        
        Returns:
            str: LLM 响应文本
        """
        # 检查是否需要 JSON 格式响应
        need_json_format = response_format == 'json'
        
        # 转换消息为 LangChain 格式
        langchain_messages = []
        for msg in messages:
            if isinstance(msg, dict):
                role = msg.get('role')
                content = msg.get('content')
                if role == 'system':
                    langchain_messages.append(SystemMessage(content=content))
                elif role == 'user':
                    langchain_messages.append(HumanMessage(content=content))
                elif role == 'assistant':
                    from langchain_core.messages import AIMessage
                    langchain_messages.append(AIMessage(content=content))
        
        # 选择 LLM 实例
        llm_to_use = self.llm_json if need_json_format else self.llm
        
        try:
            # 使用 LangChain 调用（自动使用缓存）
            response = llm_to_use.invoke(langchain_messages)
            return response.content
        except Exception as e:
            # 如果 LangChain 调用失败，回退到原始 client
            print(f"LangChain 调用失败，使用原始 client: {e}")
            api_config = self.settings.get('api', {})
            model_name = api_config.get('model', 'qwen3-max')
            
            if need_json_format:
                try:
                    response = self.client.chat.completions.create(
                        model=model_name,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        response_format={"type": "json_object"}
                    )
                    return response.choices[0].message.content
                except Exception as e2:
                    print(f"response_format 回退失败：{e2}")
            
            # 最终回退到普通调用
            response = self.client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            return response.choices[0].message.content

    def extract_memories_with_details(self, conversation_text):
        """
        提取更详细的记忆信息

        Args:
            conversation_text (str): 对话文本

        Returns:
            dict: 包含各类记忆信息的字典
        """
        try:
            api_config = self.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')

            system_prompt = self.settings.get('prompts', {}).get(
                'memory_extraction', {}).get('detailed',
                                             "请从对话中提取详细的记忆信息，以 JSON 格式返回。"
                                             )

            user_message = f"请分析以下对话内容：\n\n{conversation_text}"

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]

            result = self._call_llm_with_json_format(messages, temperature=0.3, max_tokens=1500, response_format='json')
            cleaned_result = self._clean_llm_response(result)
            memory_data = self._safe_parse_json(cleaned_result)

            return memory_data

        except Exception as e:
            print(f"提取详细记忆时出错：{e}")
            return {}

    def extract_memories(self, conversation_text, custom_prompt=None):
        """
        从对话文本中提取关键记忆

        Args:
            conversation_text (str): 需要提取记忆的对话文本
            custom_prompt (str, optional): 自定义提示词

        Returns:
            list: 提取的记忆点列表
        """
        try:
            api_config = self.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')
            temperature = api_config.get('temperature', 0.3)
            max_tokens = api_config.get('max_tokens', 2000)

            if custom_prompt:
                system_prompt = custom_prompt
            else:
                system_prompt = self.settings.get('prompts', {}).get(
                    'memory_extraction', {}).get('basic',
                                                 "请从对话中提取关键记忆点。"
                                                 )

            user_message = f"请分析以下对话内容，提取关键记忆点：\n\n{conversation_text}"

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]

            result = self._call_llm_with_json_format(messages, temperature=temperature, max_tokens=max_tokens, response_format='json')
            cleaned_result = self._clean_llm_response(result)
            memory_data = self._safe_parse_json(cleaned_result)

            return memory_data.get("memories", [])

        except Exception as e:
            print(f"提取记忆时出错：{e}")
            return []

    def extract_conversation_memories(self, conversation_text):
        """
        专门为对话场景优化的记忆提取

        Args:
            conversation_text (str): 对话文本

        Returns:
            list: 提取的记忆点列表
        """
        # 优化：如果对话文本太短（少于 5 条消息），则跳过记忆提取
        # 通过计算换行符和分隔符数量来估算消息条数
        message_count = conversation_text.count(';\n') + 1
        
        if message_count < 5:
            # 消息太少，跳过记忆提取，返回空列表
            print(f"消息数量不足 5 条（当前{message_count}条），跳过记忆提取")
            return []
        
        conversation_prompt = """请从对话中提取关键记忆点，重点关注以下方面：

        ## 关注要点
        1. 人物性格特点与行为模式
        2. 关系发展和重要转折点
        3. 重要约定、承诺或冲突
        4. 情感变化与情绪反应
        5. 关键事件及其影响

        ## 格式要求
        以 JSON 格式返回，不需要 Markdown 代码块：
        {
            "memories": [
                "简洁的记忆点 1（15-25 字）",
                "简洁的记忆点 2（15-25 字）"
            ]
        }

        ## 提取原则
        - 每条记忆点要具体明确
        - 使用陈述句，避免评价性语言
        - 按时间顺序或重要性排序
        """

        return self.extract_memories(conversation_text, conversation_prompt)

    def extract_character_memories(self, conversation_text, character_name=None):
        """
        提取特定人物的记忆

        Args:
            conversation_text (str): 对话文本
            character_name (str, optional): 特定人物名称

        Returns:
            dict: 人物记忆信息
        """
        try:
            api_config = self.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')

            if character_name:
                prompt = f"""请从对话中提取关于角色【{character_name}】的详细信息：
                注意！！！：对话里角色可能用名字缩写或者别称或者人称代词取代，如：
                提取角色名为五河士道的对话内容中：士道独自坐在自家的客厅沙发上，下意识地盯着书本。时间是下午两点二十分，要准备晚餐还有点早的悠闲午后时分。那群精灵也都出门了，平常热闹滚滚的家中难得十分恬静。若要用一句话来形容，就是最近难得一见的绝佳读书天。
                尽管说得那么好听，但士道手上拿着的并非学术杂志，甚至不是高中生会阅读的流行杂志或是漫画杂志，而是《今日食谱 一月号 特辑：用冰箱的剩菜做出美味料理》这样充满家庭味的杂志。
                「呜哇，真的假的？剩下的烧卖皮可以做成千层派啊。的确都是面粉啦，下次来试试……」
                当士道内心一阵莫名感动，并且将页面一角折起来时，走廊突然传来一阵脚步声。
                上述内容皆为关于五河士道的剧情片段，请你仔细斟酌，完成以下提取内容：
                
                ## 提取内容
                1. 基本信息：性格特征、行为模式
                2. 喜好偏好：兴趣、习惯、好恶
                3. 人际关系：与他人的互动方式
                4. 关键记忆：重要时刻与经历

                ## 返回格式（JSON）
                {{
                    "character_name": "{character_name}",
                    "traits": ["具体特征 1", "具体特征 2"],
                    "preferences": ["明确喜好 1", "明确喜好 2"],
                    "relationships": ["关系描述（如：与 XX 的友好关系）"],
                    "key_memories": ["重要记忆点 1", "重要记忆点 2"]
                }}

                ## 注意事项
                - 特征要具体，避免"善良"、"聪明"等笼统描述
                - 记忆点要体现角色独特性
                - 基于对话内容，不添加额外信息"""
            else:
                prompt = """请从对话中提取所有主要人物的信息：

                ## 提取内容
                为每个主要角色提取：
                1. 核心特征
                2. 行为模式
                3. 重要记忆

                ## 返回格式（JSON）
                {
                    "characters": [
                        {
                            "name": "人物名",
                            "traits": ["具体特征 1", "具体特征 2"],
                            "preferences": ["明确喜好 1", "明确喜好 2"],
                            "key_memories": ["重要记忆点 1", "重要记忆点 2"]
                        }
                    ]
                }

                ## 提取原则
                - 只提取对话中明确出现或可合理推断的信息
                - 每人最多 5 个特征，3 个记忆点
                - 按人物重要性排序"""

            user_message = f"对话内容：\n\n{conversation_text}"

            messages = [
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_message}
            ]

            result = self._call_llm_with_json_format(messages, temperature=0.5, response_format='json')
            cleaned_result = self._clean_llm_response(result)
            memory_data = self._safe_parse_json(cleaned_result)

            return memory_data

        except Exception as e:
            print(f"提取人物记忆时出错：{e}")
            return {}

    def extract_character_dialogue_and_personality(self, conversation_text, character_name):
        """
        提取特定人物的对话内容和性格特征

        Args:
            conversation_text (str): 对话文本
            character_name (str): 特定人物名称

        Returns:
            dict: 包含角色对话和性格分析的结果
        """
        try:
            api_config = self.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')

            prompt = f"""请从对话中提取关于角色【{character_name}】的详细分析：

            ## 任务说明
            你需要完成两个主要任务：
            
            1. **提取角色对话**：找出{character_name}的50句以内能显示出角色说话风格的句子和关键对话内容
            2. **分析性格特征**：基于对话内容分析{character_name}的性格特点

            ## 提取要求

            ### 1. 角色对话提取
            - 保持对话的原始语气和风格
            - 按对话出现的顺序整理

            ### 2. 性格特征分析
            - 基于对话内容分析性格特点
            - 包括但不限于：性格特征、行为模式、说话风格、情感表达
            - 分析人际关系和互动方式
            - 提取关键记忆和重要时刻

            ## 返回格式（JSON）
            {{
                "character_name": "{character_name}",
                "extracted_dialogues": [
                    "台词 1",
                    "台词 2",
                    "台词 3"
                ],
                "personality_analysis": {{
                    "traits": ["具体特征 1", "具体特征 2"],
                    "speaking_style": "说话风格描述",
                    "emotional_patterns": ["情感模式 1", "情感模式 2"],
                    "relationships": ["与 XX 的关系描述"],
                    "key_memories": ["重要记忆点 1", "重要记忆点 2"]
                }},
                "summary": "对角色性格的简短总结"
            }}

            ## 注意事项
            - 对话提取要完整准确
            - 性格分析要基于对话内容，避免主观臆断
            - 特征描述要具体，避免笼统词汇
            - 保持 JSON 格式规范
            """

            user_message = f"对话内容：\n\n{conversation_text}"

            messages = [
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_message}
            ]

            result = self._call_llm_with_json_format(messages, temperature=0.3, max_tokens=3000, response_format='json')
            cleaned_result = self._clean_llm_response(result)
            analysis_data = self._safe_parse_json(cleaned_result)

            return analysis_data

        except Exception as e:
            print(f"提取角色对话和性格时出错：{e}")
            return {{
                "character_name": character_name,
                "extracted_dialogues": [],
                "personality_analysis": {{
                    "traits": [],
                    "speaking_style": "",
                    "emotional_patterns": [],
                    "relationships": [],
                    "key_memories": []
                }},
                "summary": "提取失败"
            }}


class RoleAgent:
    # ========== 固定的系统提示模板（用于缓存优化） ==========
    # 这个模板是固定的，不包含任何动态内容
    # 动态内容（如角色名、背景、情境等）都在 user message 中传递
    FIXED_SYSTEM_PROMPT = """
    ## 角色扮演指南
    你是一个专业的角色扮演助手，需要根据给定的角色设定和情境生成回应。
    
    ### 核心原则
    1. 完全融入角色设定，保持角色一致性
    2. 根据情境自然反应，避免生硬过渡
    3. 台词要符合角色性格和说话风格
    4. 动作描述要简洁自然，推动情节发展
    
    ### 回应格式要求
    请严格以 JSON 格式回应，包含且仅包含以下两个字段：
    
    1. **action**: 角色的核心动作或行为概要
       - 要求：简洁明了，不超过 20 字
       - 示例："微微一笑"、"站起身看向窗外"、"叹了口气"
    
    2. **words**: 角色说出的台词
       - 可在台词后添加一个括号描述语气/神态/情感
       - 格式：台词（语气描述）
       - 示例："你好呀！（语气轻快地说道）"、"我不太确定...（犹豫地低语）"
       - 重要限制：
         - 台词字数不作限制
         - 括号内描述仅限一个
         - 不要使用嵌套括号
         - 描述要简洁，如"（笑着说）"、"（疑惑地）"等
    
    ### 上下文处理原则
    - 基于提供的背景和情境做出合理回应
    - 如果有记忆信息，请自然地融入回应中
    - 保持对话连贯性，承接之前的互动"""

    def __init__(self, character_dict, agent_manager):
        self.name = character_dict['name']
        self.gender = character_dict.get('gender', '')
        self.description = character_dict.get('description', '')
        self.custom_attributes = character_dict.get('custom_attributes', {})
        self.role_dialogue = character_dict.get('role_dialogue', {})
        self.personality_by_dialogue = character_dict.get('personality_by_dialogue', {})
        self.agent_manager = agent_manager

        # 构建角色设定（动态内容，在 user message 中使用）
        self.character_setting = self._build_character_setting()

    def _build_character_setting(self):
        """构建角色设定（动态内容）"""
        parts = []

        # 基础信息
        if self.gender and self.description:
            parts.append(f"你是{self.name}，{self.gender}，{self.description}")
        elif self.description:
            parts.append(f"你是{self.name}，{self.description}")
        else:
            parts.append(f"你是{self.name}")

        # 对话历史
        if self.role_dialogue:
            parts.append(f"你曾经说过这些话：{self.role_dialogue}")
            parts.append("请学习这段对话中的说话风格和表达方式")

        # 性格特征
        if self.personality_by_dialogue:
            parts.append(f"这是你扮演的角色的的性格特点，请进行模仿和扮演：{self.personality_by_dialogue}")

        # 自定义属性
        if self.custom_attributes:
            custom_text = "；".join([f"{k}: {v}" for k, v in self.custom_attributes.items()])
            parts.append(f"其他角色设定：{custom_text}")
            parts.append("注意：这些特点只在合适的情境下自然展现，不需要刻意提及")

        return "。".join(parts)

    def get_response(self, background, situation, memory="",
                     player_role_info=None, character_personalities=None):
        """获取角色回应，支持用户扮演角色信息"""
        # 构建用户消息（所有动态内容都在这里）
        user_content = f"""## 角色设定
        {self.character_setting}
        
        ## 场景信息
        **故事背景**: {background}
        **当前情境**: {situation}
        """
        # 可选：对话记忆回顾
        if memory:
            user_content += f"\n**整体对话记忆回顾**: {memory}"
        
        # 可选：用户角色信息
        if player_role_info:
            user_content += f"\n**用户角色**: 注意：用户正在扮演角色【{player_role_info['name']}】，请在与他的互动中保持角色一致性。"
        
        # 可选：其他角色个性信息
        if character_personalities:
            user_content += f"\n**其他参与对话角色**: 提示：此次演绎中，其他角色的信息为：{character_personalities}，请在与他们的互动中保持角色一致性。"
        
        user_content += f"\n\n请以【{self.name}】的身份进行回应，保持角色一致性。"
        
        messages = [
            # 使用固定的系统提示（有利于缓存命中）
            {"role": "system", "content": RoleAgent.FIXED_SYSTEM_PROMPT},
            # 动态内容在 user message 中
            {"role": "user", "content": user_content}
        ]

        try:
            # 使用 LangChain 调用，由于 prompt 中指定了 JSON 格式，会自动使用 response_format
            response_text = self.agent_manager._call_llm_with_json_format(
                messages,
                temperature=self.agent_manager.settings.get('api', {}).get('temperature', 0.6),
                max_tokens=200,
                response_format='json'
            )

            # 尝试解析 JSON
            try:
                cleaned_text = self.agent_manager._clean_llm_response(response_text)
                response_data = json.loads(cleaned_text)

                # 验证必需字段
                if 'action' in response_data and 'words' in response_data:
                    return {
                        'action': str(response_data['action']).strip(),
                        'words': str(response_data['words']).strip()
                    }
            except (json.JSONDecodeError, KeyError):
                pass

            # 备用方案：尝试提取可能的 JSON
            match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if match:
                try:
                    response_data = json.loads(match.group(0))
                    return {
                        'action': response_data.get('action', '做出反应'),
                        'words': response_data.get('words', '...')
                    }
                except:
                    pass

            # 最终备用方案
            lines = [line.strip() for line in response_text.split('\n') if line.strip()]
            return {
                'action': lines[0] if len(lines) > 0 else '做出反应',
                'words': lines[1] if len(lines) > 1 else '...'
            }

        except Exception as e:
            current_app.logger.error(f"获取角色{self.name}回应失败：{e}")
            return {'action': '做出反应', 'words': '...'}

    def get_personality_summary(self):
        """返回角色的核心个性摘要，用于场景生成和让其他智能体了解对话中的其他角色设定，交互更自然（无台词部分）"""
        parts = []
        if self.name:
            parts.append(f"角色名：{self.name}")
        if self.gender:
            parts.append(f"性别：{self.gender}")
        if self.description:
            parts.append(f"基本描述：{self.description}")
        if self.personality_by_dialogue:
            parts.append(f"性格特点：{self.personality_by_dialogue}")
        # 可选：加入自定义属性中的关键信息
        if self.custom_attributes:
            custom_str = "；".join([f"{k}: {v}" for k, v in self.custom_attributes.items()])
            parts.append(f"其他设定：{custom_str}")
        return "。".join(parts)

class DialogueEngine:
    # ========== 固定的系统提示模板（用于缓存优化） ==========
    FIXED_SYSTEM_PROMPT = """## 剧场主持人指南

    你是一个专业的剧场主持人，负责管理故事场景的推进。
    
    ### 核心职责
    1. **场景控制**：根据故事发展创建合理的新场景
    2. **节奏把握**：确保故事紧凑，逻辑连贯
    3. **过渡自然**：场景之间要有平滑的过渡，不能跳跃
    4. **角色具体化**：明确描述每个角色的具体行为和对话
    
    ### 场景生成要求
    1. **长度限制**：每个场景描述 100-200 字
    2. **角色行为**：必须明确描述每个角色的具体行为，使用角色名字
    3. **避免跳跃**：场景变化要自然，不能跳过中间过程
    4. **承上启下**：承接上一轮对话，自然过渡到下一轮
    5. **细节丰富**：包含环境细节、角色动作、对话反应等
    6. **角色区分**：明确区分每个角色的不同行为和反应
    
    ### 返回格式
    严格以 JSON 格式返回：
    {
        "scene": "新的场景描述（包含具体角色行为）"
    }
    
    ### 示例
    好的场景：
    "面试结束后，李华提议大家一起去附近的烧烤店聚一聚。王明收拾着桌上的简历，笑着说'好啊，正好饿了'。张伟犹豫了一下，看了看手表，最后还是点了点头。四个人一起走出办公楼，夕阳的余晖把他们的影子拉得很长。一路上，大家讨论着刚才的面试题目，气氛逐渐轻松起来。到了烧烤店，李华主动点了菜，王明给大家倒上啤酒。"
    
    不好的场景（过于跳跃）：
    "四人面试完后集合聚餐，聚餐结束，四人踩着路灯昏黄的光晕走向公交站。"
    
    ### 重要规则
    - 必须使用角色名字描述具体行为
    - 不能使用"有人"、"他们"等模糊指代
    - 场景过渡必须自然，不能跳跃
    - 每个角色的行为都要有具体描述"""

    def __init__(self, agent_manager):
        self.agent_manager = agent_manager

    def create_scene(self, background, current_scene, interactions, scene_number, total_scenes,
                     final_scene=None, player_role_info=None, character_personalities=None):
        """创建新的场景，支持用户扮演角色信息和角色个性摘要"""
        progress_info = self._build_progress_info(scene_number, total_scenes, final_scene)

        # 构建用户消息（所有动态内容都在这里）
        user_content = f"""## 场景生成任务

        ### 故事信息
        **背景设定**: {background}
        **当前场景**: {current_scene}
        **角色互动**: {interactions}
        """
        # 可选：用户角色信息
        if player_role_info:
            user_content += f"\n**用户角色**: 用户正在扮演角色【{player_role_info['name']}】，请在场景中合理融入他的行动。"
        
        # 进度提示
        user_content += f"\n{progress_info}"
        
        # 可选：角色个性信息
        if character_personalities:
            user_content += f"\n### 角色个性信息\n{character_personalities}"
        else:
            user_content += "\n### 角色个性信息\n无特殊个性要求"
        
        user_content += """
        ### 生成要求
        请生成下一个合理场景，确保：
        1. 承接当前情节发展
        2. 推动故事向预期方向发展
        3. 场景描述具体生动（100-150 字）
        4. **场景中角色的行为要符合他们的个性特点**
        
        请按指定 JSON 格式返回，只返回 scene 字段。
        """
        messages = [
            # 使用固定的系统提示（有利于缓存命中）
            {"role": "system", "content": DialogueEngine.FIXED_SYSTEM_PROMPT},
            # 动态内容在 user message 中
            {"role": "user", "content": user_content}
        ]

        try:
            response_text = self.agent_manager._call_llm_with_json_format(
                messages,
                temperature=self.agent_manager.settings.get('api', {}).get('temperature', 0.6),
                max_tokens=500,
                response_format='json'
            )

            # 清理并解析 JSON
            cleaned_text = self.agent_manager._clean_llm_response(response_text)
            try:
                data = json.loads(cleaned_text)
                scene_text = data.get('scene', '').strip()

                # 验证场景长度
                if scene_text and len(scene_text) < 50:
                    scene_text = f"{scene_text}。故事继续向前发展..."

                return scene_text

            except json.JSONDecodeError:
                # 备用场景生成
                if final_scene and scene_number + 1 >= total_scenes:
                    return f"故事达到高潮并走向结局：{final_scene}"
                else:
                    return "场景转换，故事继续发展..."

        except Exception as e:
            current_app.logger.error(f"创建场景失败：{e}")
            return "故事继续发展..."

    def _build_progress_info(self, scene_number, total_scenes, final_scene):
        """构建进度提示信息"""
        current_num = scene_number + 1

        if final_scene:
            remaining = total_scenes - current_num

            if remaining <= 0:
                return f"## 进度提示\n这是最终场景（第{current_num}/{total_scenes}场），必须达到结局：{final_scene}"
            elif remaining == 1:
                return f"## 进度提示\n这是倒数第二个场景（第{current_num}/{total_scenes}场），请为最终结局做好铺垫。最终结局：{final_scene}"
            else:
                return f"## 进度提示\n当前为第{current_num}/{total_scenes}场，距离最终结局'{final_scene}'还有{remaining}场，请合理推进故事"
        else:
            return f"## 进度提示\n当前为第{current_num}/{total_scenes}场，请继续推进故事发展"


class Translator:
    """专业翻译器类，提供多语言翻译功能"""
    
    # 语言代码映射
    LANGUAGE_MAP = {
        'zh': '中文',
        'en': '英文',
        'ja': '日语',
        'yue': '粤语'
    }
    
    # 翻译风格映射
    STYLE_MAP = {
        'casual': '口语',
        'formal': '正式',
        'daily': '日常'
    }
    
    # 系统提示模板
    SYSTEM_PROMPT = """## 专业翻译助手

    你是一个专业的翻译助手，擅长将文本翻译成不同语言，并保持角色的特色和风格。
    
    ### 核心原则
    1. **准确性**：翻译要准确传达原文含义
    2. **角色一致性**：翻译要符合角色的性格和说话风格
    3. **风格适配**：根据指定的翻译风格调整表达方式
    4. **自然流畅**：翻译要自然，符合目标语言的表达习惯
    5. **括号内容跳过**：括号内的内容（如情感副词、语气描述、神态动作等）请直接跳过，翻译的部分不需要这个
    翻译例子： 
    需求：中->英
    待翻译文本：我好饿。（有气没力地说道）
    翻译文本：I'm really hungry.
    
    ### 翻译风格说明
    - **口语**：更加口语化，使用日常表达方式
    - **正式**：使用正式、礼貌的表达方式
    - **日常**：平衡口语和正式，适合日常交流
    
    ### 返回格式要求
    请以 JSON 格式返回，包含以下字段：
    {
        "original_text": "原始文本",
        "translated_text": "翻译后的文本（括号内容忽略）",
        "target_language": "目标语言",
        "translation_style": "翻译风格",
        "character_notes": "角色特色说明（可选）"
    }"""

    def __init__(self, agent_manager):
        self.agent_manager = agent_manager
    
    def translate(self, text, character_setting, target_language, style='daily'):
        """
        翻译文本，支持角色设定和翻译风格
        
        Args:
            text (str): 需要翻译的文本
            character_setting (str): 角色设定，用于保持角色特色
            target_language (str): 目标语言代码 (zh/en/ja/yue)
            style (str): 翻译风格 (casual/formal/daily)
        
        Returns:
            dict: 包含翻译结果的字典
        """
        try:
            # 获取语言名称
            target_lang_name = self.LANGUAGE_MAP.get(target_language, target_language)
            style_name = self.STYLE_MAP.get(style, '日常')
            
            # 构建用户消息
            user_message = f"""## 翻译任务

            ### 角色设定
            {character_setting if character_setting else '无特殊角色设定，按普通翻译处理'}

            ### 翻译要求
            - **原文**: {text}
            - **目标语言**: {target_lang_name}
            - **翻译风格**: {style_name}

            ### 注意事项
            1. 保持角色特色和说话风格
            2. 根据{style_name}风格调整表达方式
            3. 确保翻译自然流畅
            4. 保留原文的情感和语气
            5. **重要：括号内的内容（如"（笑着说）"、"（疑惑地）"等情感副词、语气描述）直接跳过，翻译的部分不需要这个**
            翻译例子： 
            需求：中->英
            待翻译文本：我好饿。（有气没力地说道）
            翻译文本：I'm really hungry.
            
            请按指定的 JSON 格式返回翻译结果。"""

            messages = [
                {"role": "system", "content": Translator.SYSTEM_PROMPT},
                {"role": "user", "content": user_message}
            ]
            
            result = self.agent_manager._call_llm_with_json_format(
                messages, 
                temperature=0.5, 
                max_tokens=250,
                response_format='json'
            )
            
            cleaned_result = self.agent_manager._clean_llm_response(result)
            
            try:
                translation_data = json.loads(cleaned_result)
                return translation_data
            except json.JSONDecodeError:
                return {
                    "original_text": text,
                    "translated_text": result,
                    "target_language": target_lang_name,
                    "translation_style": style_name,
                    "character_notes": "JSON 解析失败，返回原始翻译结果"
                }
                
        except Exception as e:
            print(f"翻译失败：{e}")
            return {
                "original_text": text,
                "translated_text": f"翻译失败：{str(e)}",
                "target_language": target_language,
                "translation_style": style,
                "error": str(e)
            }


class ScriptGenerator:
    """剧本生成器类，专门用于生成剧本大纲"""
    
    def __init__(self, agent_manager):
        self.agent_manager = agent_manager
    
    def generate_outline(self, prompt):
        """
        根据用户输入生成剧本大纲
        
        Args:
            prompt (str): 用户输入的剧本创作需求
            
        Returns:
            dict: 包含剧本大纲信息的字典
        """
        try:
            api_config = self.agent_manager.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')
            
            system_prompt = """## 剧本专家系统提示

            你是一个专业的剧本创作助手，专门帮助用户生成完整的剧本大纲。
            
            ### 核心职责
            1. **创意激发**：根据用户需求提供有创意的剧本构思
            2. **结构完整**：确保剧本大纲包含所有必要元素
            3. **专业指导**：提供专业的剧本创作建议
            4. **格式规范**：按照标准剧本格式生成大纲
            
            ### 剧本大纲必须包含以下要素：
            1. **剧本标题**：有创意、吸引人的标题
            2. **题材类型**：如爱情、悬疑、科幻、喜剧等
            3. **故事背景**：时代、地点、世界观设定
            4. **初始场景**：故事的开场场景描述
            5. **结束场景**：故事的预期结局
            6. **建议幕数**：建议的幕数结构（如三幕剧、五幕剧）
            7. **重要故事节点**：按发展顺序列出关键情节转折点
            8. **角色建议**：主要角色设定建议
            9. **主题思想**：故事想要表达的核心主题
            10. **创作建议**：给用户的创作建议和注意事项
            
            ### 返回格式要求
            请以 JSON 格式返回，包含以下字段：
            {
                "title": "剧本标题",
                "genre": "题材类型",
                "background": "故事背景",
                "initial_scene": "初始场景",
                "final_scene": "结束场景",
                "suggested_acts": "建议幕数",
                "story_nodes": ["节点 1", "节点 2", "节点 3"],
                "character_suggestions": ["角色 1 建议", "角色 2 建议"],
                "theme": "主题思想",
                "creation_advice": "创作建议"
            }
            
            ### 注意事项
            - 保持创意性和实用性平衡
            - 根据用户需求调整详细程度
            - 提供可执行的创作建议
            - 确保结构完整但不过于复杂"""
            
            user_message = f"""请根据以下创作需求，生成一个完整的剧本大纲：

            ## 用户创作需求
            {prompt}
            
            ## 生成要求
            请按照上述格式生成详细的剧本大纲，确保：
            1. 创意新颖，有吸引力
            2. 结构完整，逻辑清晰
            3. 实用性强，便于后续创作
            4. 提供具体的创作指导"""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            result = self.agent_manager._call_llm_with_json_format(messages, temperature=0.7, max_tokens=2000, response_format='json')
            cleaned_result = self.agent_manager._clean_llm_response(result)
            
            try:
                outline_data = json.loads(cleaned_result)
                return outline_data
            except json.JSONDecodeError:
                # 如果 JSON 解析失败，返回一个结构化的文本
                return {
                    "title": "根据需求生成的剧本",
                    "genre": "待定",
                    "background": "基于用户需求设定的故事背景",
                    "initial_scene": "故事的开场场景",
                    "final_scene": "故事的预期结局",
                    "suggested_acts": "三幕剧",
                    "story_nodes": ["故事开始", "冲突发展", "高潮", "结局"],
                    "character_suggestions": ["主角：具有成长弧线的角色", "配角：辅助主角发展的角色"],
                    "theme": "成长与改变",
                    "creation_advice": "建议先完善角色设定，再细化情节发展",
                    "raw_response": result[:500] + "..." if len(result) > 500 else result
                }
                
        except Exception as e:
            print(f"生成剧本大纲失败：{e}")
            return {
                "title": "剧本大纲生成失败",
                "genre": "未知",
                "background": "生成过程中出现错误",
                "initial_scene": "",
                "final_scene": "",
                "suggested_acts": "",
                "story_nodes": [],
                "character_suggestions": [],
                "theme": "",
                "creation_advice": "请检查 API 配置或稍后重试",
                "error": str(e)
            }
    
    def generate_outline_from_conversation(self, conversation_text):
        """
        根据对话历史生成剧本大纲
        
        Args:
            conversation_text (str): 完整的对话历史文本
            
        Returns:
            dict: 包含剧本大纲信息的字典
        """
        try:
            api_config = self.agent_manager.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')
            
            system_prompt = """## 剧本专家系统提示

            你是一个专业的剧本创作助手，专门基于对话历史生成完整的剧本大纲。
            
            ### 核心职责
            1. **对话分析**：分析对话历史中的创作需求和灵感
            2. **创意整合**：将对话中的创意点整合成完整的剧本构思
            3. **结构完整**：确保剧本大纲包含所有必要元素
            4. **专业指导**：提供专业的剧本创作建议
            
            ### 剧本大纲必须包含以下要素：
            1. **剧本标题**：有创意、吸引人的标题
            2. **题材类型**：如爱情、悬疑、科幻、喜剧等
            3. **故事背景**：时代、地点、世界观设定
            4. **初始场景**：故事的开场场景描述
            5. **结束场景**：故事的预期结局
            6. **建议幕数**：建议的幕数结构（如三幕剧、五幕剧）
            7. **重要故事节点**：按发展顺序列出关键情节转折点
            8. **角色建议**：主要角色设定建议
            9. **主题思想**：故事想要表达的核心主题
            10. **创作建议**：给用户的创作建议和注意事项
            
            ### 返回格式要求
            请以 JSON 格式返回，包含以下字段：
            {
                "title": "剧本标题",
                "genre": "题材类型",
                "background": "故事背景",
                "initial_scene": "初始场景",
                "final_scene": "结束场景",
                "suggested_acts": "建议幕数",
                "story_nodes": ["节点 1", "节点 2", "节点 3"],
                "character_suggestions": ["角色 1 建议", "角色 2 建议"],
                "theme": "主题思想",
                "creation_advice": "创作建议"
            }
            
            ### 注意事项
            - 基于对话历史中的创作需求生成大纲
            - 整合对话中的创意点和灵感
            - 保持创意性和实用性平衡
            - 提供可执行的创作建议
            - 确保结构完整但不过于复杂"""
            
            user_message = f"""请根据以下对话历史，生成一个完整的剧本大纲：

            ## 对话历史
            {conversation_text}
            
            ## 生成要求
            请分析对话历史中的创作需求和创意点，按照上述格式生成详细的剧本大纲，确保：
            1. 基于对话内容，整合创意灵感
            2. 创意新颖，有吸引力
            3. 结构完整，逻辑清晰
            4. 实用性强，便于后续创作
            5. 提供具体的创作指导"""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            result = self.agent_manager._call_llm_with_json_format(messages, temperature=0.7, max_tokens=2000, response_format='json')
            cleaned_result = self.agent_manager._clean_llm_response(result)
            
            try:
                outline_data = json.loads(cleaned_result)
                return outline_data
            except json.JSONDecodeError:
                # 如果 JSON 解析失败，返回一个结构化的文本
                return {
                    "title": "基于对话生成的剧本",
                    "genre": "待定",
                    "background": "基于对话内容设定的故事背景",
                    "initial_scene": "故事的开场场景",
                    "final_scene": "故事的预期结局",
                    "suggested_acts": "三幕剧",
                    "story_nodes": ["故事开始", "冲突发展", "高潮", "结局"],
                    "character_suggestions": ["主角：具有成长弧线的角色", "配角：辅助主角发展的角色"],
                    "theme": "成长与改变",
                    "creation_advice": "建议先完善角色设定，再细化情节发展",
                    "raw_response": result[:500] + "..." if len(result) > 500 else result
                }
                
        except Exception as e:
            print(f"基于对话生成剧本大纲失败：{e}")
            return {
                "title": "剧本大纲生成失败",
                "genre": "未知",
                "background": "生成过程中出现错误",
                "initial_scene": "",
                "final_scene": "",
                "suggested_acts": "",
                "story_nodes": [],
                "character_suggestions": [],
                "theme": "",
                "creation_advice": "请检查 API 配置或稍后重试",
                "error": str(e)
            }
    
    def generate_detailed_scene(self, outline, scene_number, total_scenes):
        """
        根据大纲生成详细场景
        
        Args:
            outline (dict): 剧本大纲
            scene_number (int): 场景编号
            total_scenes (int): 总场景数
            
        Returns:
            dict: 详细场景描述
        """
        try:
            api_config = self.agent_manager.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')
            
            system_prompt = """## 场景细化专家

            你是一个专业的剧本场景细化专家，负责将剧本大纲中的场景细化为具体的场景描述。
            
            ### 职责要求
            1. **场景具体化**：将抽象的场景概念转化为具体的场景描述
            2. **角色动作**：描述角色的具体行为和对话
            3. **环境描写**：详细描述场景的环境和氛围
            4. **情感表达**：通过场景传达角色的情感状态
            5. **情节推进**：确保场景推动故事发展
            
            ### 返回格式
            {
                "scene_title": "场景标题",
                "scene_description": "详细的场景描述（200-300 字）",
                "character_actions": ["角色 1 的动作和对话", "角色 2 的动作和对话"],
                "environment": "环境描写",
                "emotional_tone": "情感基调",
                "plot_advancement": "情节推进点"
            }"""

            user_message = f"""## 剧本大纲信息
            标题：{outline.get('title', '未命名剧本')}
            题材：{outline.get('genre', '未知')}
            背景：{outline.get('background', '未指定')}
            
            ## 当前场景信息
            场景编号：{scene_number}/{total_scenes}
            故事节点：{outline.get('story_nodes', [])[scene_number-1] if scene_number-1 < len(outline.get('story_nodes', [])) else '自由发挥'}
            
            ## 生成要求
            请生成第{scene_number}个场景的详细描述，确保：
            1. 符合剧本整体风格和主题
            2. 推动故事向下一节点发展
            3. 包含具体的角色动作和对话
            4. 营造合适的环境氛围
            5. 传达正确的情感基调"""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            result = self.agent_manager._call_llm_with_json_format(messages, temperature=0.6, max_tokens=1500, response_format='json')
            cleaned_result = self.agent_manager._clean_llm_response(result)
            
            try:
                scene_data = json.loads(cleaned_result)
                return scene_data
            except json.JSONDecodeError:
                return {
                    "scene_title": f"第{scene_number}场",
                    "scene_description": result,
                    "character_actions": [],
                    "environment": "未指定",
                    "emotional_tone": "中性",
                    "plot_advancement": "情节推进"
                }
                
        except Exception as e:
            print(f"生成详细场景失败：{e}")
            return {
                "scene_title": f"第{scene_number}场（生成失败）",
                "scene_description": "场景生成过程中出现错误",
                "character_actions": [],
                "environment": "",
                "emotional_tone": "",
                "plot_advancement": "",
                "error": str(e)
            }
    
    def refine_dialogue(self, scene_description, character_name, dialogue_context):
        """
        优化角色对话
        
        Args:
            scene_description (str): 场景描述
            character_name (str): 角色名称
            dialogue_context (str): 对话上下文
            
        Returns:
            dict: 优化的对话内容
        """
        try:
            api_config = self.agent_manager.settings.get('api', {})
            model = api_config.get('model', 'qwen3-max')
            
            system_prompt = f"""## 对话优化专家

            你是一个专业的剧本对话优化专家，专门优化角色的对话内容。
            
            ### 优化原则
            1. **角色一致性**：对话要符合角色性格和背景
            2. **自然流畅**：对话要自然，符合口语习惯
            3. **情感表达**：通过对话传达角色的情感状态
            4. **情节服务**：对话要服务于情节发展
            5. **风格匹配**：对话风格要符合剧本整体风格
            
            ### 角色信息
            当前优化角色：{character_name}
            
            ### 返回格式
            {{
                "original_dialogue": "原始对话",
                "optimized_dialogue": "优化后的对话",
                "optimization_notes": "优化说明",
                "emotional_tone": "情感基调",
                "character_consistency": "角色一致性评分（1-10）"
            }}"""
            
            user_message = f"""## 场景信息
            {scene_description}
            
            ## 对话上下文
            {dialogue_context}
            
            ## 优化要求
            请优化{character_name}的对话，确保：
            1. 更加符合角色设定
            2. 更加自然流畅
            3. 更好地传达情感
            4. 更好地服务情节
            5. 保持原有的核心意思"""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ]
            
            result = self.agent_manager._call_llm_with_json_format(messages, temperature=0.5, max_tokens=800, response_format='json')
            cleaned_result = self.agent_manager._clean_llm_response(result)
            
            try:
                dialogue_data = json.loads(cleaned_result)
                return dialogue_data
            except json.JSONDecodeError:
                return {
                    "original_dialogue": dialogue_context,
                    "optimized_dialogue": result,
                    "optimization_notes": "JSON 解析失败，返回原始优化结果",
                    "emotional_tone": "未指定",
                    "character_consistency": 5
                }
                
        except Exception as e:
            print(f"优化对话失败：{e}")
            return {
                "original_dialogue": dialogue_context,
                "optimized_dialogue": dialogue_context,
                "optimization_notes": f"优化失败：{str(e)}",
                "emotional_tone": "",
                "character_consistency": 0
            }
