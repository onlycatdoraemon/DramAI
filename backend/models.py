from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
import json

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    avatar = db.Column(db.String(500), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    gender = db.Column(db.String(20), nullable=True)

    # 关系
    characters = db.relationship('Character', backref='user', lazy=True, cascade='all, delete-orphan')
    conversations = db.relationship('Conversation', backref='user', lazy=True, cascade='all, delete-orphan')
    settings = db.relationship('UserSetting', backref='user', lazy=True, uselist=False)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'avatar': self.avatar,
            'bio': self.bio,
            'gender': self.gender,
            'created_at': self.created_at.isoformat()
        }


class Character(db.Model):
    __tablename__ = 'characters'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    custom_attributes = db.Column(db.Text, default='{}')  # JSON 格式的额外属性
    role_dialogue = db.Column(db.Text, default='{}')  # JSON 格式的额外属性
    personality_by_dialogue = db.Column(db.Text, default='{}')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    avatar = db.Column(db.String(500), nullable=True)
    
    # 新增字段：GPT 模型和 SoVITS 模型
    gpt_model = db.Column(db.String(500), nullable=True)  # GPT-SoVITS GPT 模型路径
    sovits_model = db.Column(db.String(500), nullable=True)  # SoVITS 模型路径
    voice_language = db.Column(db.String(20), nullable=True)  # 输出语种：zh, en, ja, yue
    
    # 新增字段：参考语音相关
    reference_audio = db.Column(db.String(500), nullable=True)  # 参考语音文件路径
    reference_audio_text = db.Column(db.Text, nullable=True)  # 参考语音文本
    reference_audio_language = db.Column(db.String(20), nullable=True)  # 参考语音语种

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'gender': self.gender,
            'description': self.description,
            'avatar': self.avatar,  # 新增
            'custom_attributes': json.loads(self.custom_attributes) if self.custom_attributes else {},
            'role_dialogue': self.role_dialogue,
            'personality_by_dialogue': self.personality_by_dialogue,
            'gpt_model': self.gpt_model,
            'sovits_model': self.sovits_model,
            'voice_language': self.voice_language,
            'reference_audio': self.reference_audio,  # 新增：参考语音路径
            'reference_audio_text': self.reference_audio_text,  # 新增：参考语音文本
            'reference_audio_language': self.reference_audio_language,  # 新增：参考语音语种
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


class Conversation(db.Model):
    __tablename__ = 'conversations'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    background = db.Column(db.Text, nullable=False)
    initial_scene = db.Column(db.Text, nullable=False)
    final_scene = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='active')  # active, completed, paused
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # 在 Conversation 类中添加字段
    conversation_type = db.Column(db.String(20), default='agent_to_agent')  # 'agent_to_agent', 'user_participated'
    user_participation = db.Column(db.Boolean, default=False)
    max_rounds = db.Column(db.Integer, default=10)  # 最大对话轮数
    current_round = db.Column(db.Integer, default=0)  # 当前轮数

    # 添加用户扮演的角色 ID
    player_role_id = db.Column(db.Integer, db.ForeignKey('characters.id'), nullable=True)


    # 多对多关系：对话 - 角色
    characters = db.relationship('Character', secondary='conversation_characters', backref='conversations')
    messages = db.relationship('Message', backref='conversation', lazy=True, cascade='all, delete-orphan')
    user_messages = db.relationship('UserMessage', backref='conversation', lazy=True, cascade='all, delete-orphan')
    # 添加关系
    player_role = db.relationship('Character', foreign_keys=[player_role_id])
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'background': self.background,
            'initial_scene': self.initial_scene,
            'final_scene': self.final_scene,
            'status': self.status,
            'characters': [c.to_dict() for c in self.characters],
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'conversation_type': self.conversation_type,
            'user_participation': self.user_participation,
            'max_rounds': self.max_rounds,
            'current_round': self.current_round,
            'player_role_id': self.player_role_id,  # 新增
            'player_role': self.player_role.to_dict() if self.player_role else None  # 新增
        }


class ConversationCharacter(db.Model):
    __tablename__ = 'conversation_characters'

    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id'), primary_key=True)
    character_id = db.Column(db.Integer, db.ForeignKey('characters.id'), primary_key=True)


class Message(db.Model):
    __tablename__ = 'messages'

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id'), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # 'system', 'character', 'narrator'
    character_id = db.Column(db.Integer, db.ForeignKey('characters.id'), nullable=True)
    content = db.Column(db.Text, nullable=False)
    action = db.Column(db.Text, nullable=True)
    order = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 新增字段：音频路径和文本翻译
    audio_path = db.Column(db.String(500), nullable=True)  # TTS 生成的音频文件路径
    translated_text = db.Column(db.Text, nullable=True)  # 翻译后的文本

    def to_dict(self):
        return {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'role': self.role,
            'character_id': self.character_id,
            'content': self.content,
            'action': self.action,
            'order': self.order,
            'created_at': self.created_at.isoformat(),
            'audio_path': self.audio_path,  # 新增
            'translated_text': self.translated_text  # 新增
        }


class UserSetting(db.Model):
    __tablename__ = 'user_settings'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    api_key = db.Column(db.String(200), nullable=True)
    base_url = db.Column(db.String(500), nullable=True)
    model_name = db.Column(db.String(100), nullable=True)
    temperature = db.Column(db.Float, default=0.7)
    max_tokens = db.Column(db.Integer, default=2000)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'api_key': self.api_key,
            'base_url': self.base_url,
            'model_name': self.model_name,
            'temperature': self.temperature,
            'max_tokens': self.max_tokens,
            'updated_at': self.updated_at.isoformat()
        }


# 添加用户消息表
class UserMessage(db.Model):
    __tablename__ = 'user_messages'

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    order = db.Column(db.Integer, nullable=False)  # 消息顺序
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'user_id': self.user_id,
            'content': self.content,
            'order': self.order,
            'created_at': self.created_at.isoformat()
        }


# 剧本专家对话历史表
class ScriptChat(db.Model):
    __tablename__ = 'script_chats'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False, default='剧本创作对话')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    messages = db.relationship('ScriptMessage', backref='script_chat', lazy=True, cascade='all, delete-orphan')
    user = db.relationship('User', backref='script_chats')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'message_count': len(self.messages) if self.messages else 0
        }


class ScriptMessage(db.Model):
    __tablename__ = 'script_messages'

    id = db.Column(db.Integer, primary_key=True)
    script_chat_id = db.Column(db.Integer, db.ForeignKey('script_chats.id'), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'user' 或 'assistant'
    content = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(50), nullable=False, default='text')  # 'text' 或 'script_outline'
    outline_data = db.Column(db.Text, nullable=True)  # 存储剧本大纲的 JSON 数据
    order = db.Column(db.Integer, nullable=False)  # 消息顺序
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        data = {
            'id': self.id,
            'script_chat_id': self.script_chat_id,
            'role': self.role,
            'content': self.content,
            'message_type': self.message_type,
            'order': self.order,
            'created_at': self.created_at.isoformat()
        }
        
        if self.outline_data:
            try:
                data['outline_data'] = json.loads(self.outline_data)
            except:
                data['outline_data'] = {}
        
        return data
