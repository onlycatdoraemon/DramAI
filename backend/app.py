from flask import Flask, request, jsonify, send_from_directory, g, send_file, stream_with_context
from flask_cors import CORS
from flask_migrate import Migrate
import os
import yaml
from datetime import datetime, timedelta, timezone
from websocket import init_socketio
from models import db, User, Character, Conversation, Message, UserSetting, UserMessage, ScriptChat, ScriptMessage
from auth import auth_bp
from agents import AgentManager, RoleAgent, DialogueEngine, Translator, ScriptGenerator
from flask_login import LoginManager, login_required, current_user
from openai import OpenAI
import json
import random
import logging
import subprocess
import requests
from urllib.parse import urljoin
from contextlib import contextmanager
from typing import Dict, Optional, Any
import signal
import time
import psutil
import uuid

# ========== 基本配置 ==========
# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# 全局缓存配置
class ConfigCache:
    """全局配置缓存类"""
    _instance = None
    _config = None
    _last_loaded = None
    _cache_ttl = 60  # 缓存 TTL（秒）

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_config(self, config_path: str = 'config.yaml') -> dict:
        """获取配置，使用缓存"""
        now = datetime.now(timezone.utc)

        # 检查缓存是否有效
        if (self._config is not None and
                self._last_loaded is not None and
                (now - self._last_loaded).total_seconds() < self._cache_ttl):
            return self._config

        # 加载配置
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    self._config = yaml.safe_load(f)
            else:
                self._config = {}
            self._last_loaded = now
        except Exception as e:
            logger.error(f"加载配置失败：{e}")
            self._config = {}

        return self._config

    def invalidate(self):
        """使缓存失效"""
        self._config = None
        self._last_loaded = None


# 创建全局配置缓存实例
config_cache = ConfigCache()


# 数据库查询缓存
class QueryCache:
    """数据库查询缓存"""

    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._timestamps: Dict[str, datetime] = {}
        self._ttl = 300  # 5 分钟 TTL

    def get(self, key: str) -> Optional[Any]:
        """从缓存获取数据"""
        if key in self._cache:
            if (datetime.now(timezone.utc) - self._timestamps[key]).total_seconds() < self._ttl:
                return self._cache[key]
            else:
                del self._cache[key]
                del self._timestamps[key]
        return None

    def set(self, key: str, value: Any):
        """设置缓存"""
        self._cache[key] = value
        self._timestamps[key] = datetime.now(timezone.utc)

    def clear(self):
        """清空缓存"""
        self._cache.clear()
        self._timestamps.clear()


# 请求级查询缓存
query_cache = QueryCache()


# 对话生成任务缓存
class ConversationTaskCache:
    """对话生成任务缓存，用于轮询模式"""

    def __init__(self):
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._timestamps: Dict[str, datetime] = {}
        self._ttl = 300  # 5 分钟 TTL

    def create_task(self, task_id: str, conversation_id: int, user_id: int, user_input: str = None) -> str:
        """创建新任务"""
        self._tasks[task_id] = {
            'conversation_id': conversation_id,
            'user_id': user_id,
            'user_input': user_input,
            'status': 'pending',  # pending, processing, completed, error
            'current_step': 0,  # 当前处理的角色索引
            'character_agents': [],  # 角色 Agent 列表
            'character_name_to_id': {},  # 角色名到 ID 的映射
            'generated_messages': [],  # 已生成的消息
            'scene_text': '',  # 最终生成的场景
            'error': None
        }
        self._timestamps[task_id] = datetime.now(timezone.utc)
        return task_id

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        if task_id in self._tasks:
            if (datetime.now(timezone.utc) - self._timestamps[task_id]).total_seconds() < self._ttl:
                return self._tasks[task_id]
            else:
                del self._tasks[task_id]
                del self._timestamps[task_id]
        return None

    def update_task(self, task_id: str, updates: Dict[str, Any]):
        """更新任务状态"""
        if task_id in self._tasks:
            self._tasks[task_id].update(updates)
            self._timestamps[task_id] = datetime.now(timezone.utc)

    def complete_task(self, task_id: str):
        """完成任务"""
        if task_id in self._tasks:
            self._tasks[task_id]['status'] = 'completed'
            self._timestamps[task_id] = datetime.now(timezone.utc)

    def fail_task(self, task_id: str, error: str):
        """失败任务"""
        if task_id in self._tasks:
            self._tasks[task_id]['status'] = 'error'
            self._tasks[task_id]['error'] = error
            self._timestamps[task_id] = datetime.now(timezone.utc)

    def cleanup(self):
        """清理过期任务"""
        now = datetime.now(timezone.utc)
        expired_tasks = [
            task_id for task_id, ts in self._timestamps.items()
            if (now - ts).total_seconds() >= self._ttl
        ]
        for task_id in expired_tasks:
            del self._tasks[task_id]
            del self._timestamps[task_id]


# 全局对话任务缓存实例
conversation_task_cache = ConversationTaskCache()

# ========== Flask 应用初始化 ==========
app = Flask(__name__)

# 应用配置
app.config.update({
    'SECRET_KEY': os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production'),
    'SQLALCHEMY_DATABASE_URI': 'sqlite:///database.db',
    'SQLALCHEMY_TRACK_MODIFICATIONS': False,
    'UPLOAD_FOLDER': 'uploads',
    'SQLALCHEMY_ENGINE_OPTIONS': {
        'pool_pre_ping': True,  # 连接池预检查
        'pool_recycle': 300,  # 连接回收时间
    }
})

# 初始化扩展
CORS(app, supports_credentials=True)
db.init_app(app)
migrate = Migrate(app, db)

# 初始化 Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'


# ==================== 客户端断开连接错误处理 ====================
# 忽略客户端主动断开连接的错误（常见于音频/视频流播放）
@app.errorhandler(ConnectionResetError)
def handle_connection_reset(error):
    """处理客户端断开连接错误"""
    # 静默忽略，不记录日志
    return '', 499  # Nginx 约定码：客户端关闭请求


@app.errorhandler(BrokenPipeError)
def handle_broken_pipe(error):
    """处理管道破裂错误"""
    # 静默忽略，不记录日志
    return '', 499


# 用户加载器
@login_manager.user_loader
def load_user(user_id):
    """根据用户 ID 加载用户对象"""
    return db.session.get(User, int(user_id))


# 注册蓝图
app.register_blueprint(auth_bp, url_prefix='/api/auth')

# 确保上传文件夹存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# ==================== 性能优化装饰器 ====================
def cache_result(ttl: int = 300):
    """缓存函数结果装饰器"""

    def decorator(func):
        cache = {}
        timestamps = {}

        def wrapper(*args, **kwargs):
            key = f"{func.__name__}:{args}:{kwargs}"
            now = datetime.now(timezone.utc)

            if key in cache:
                if (now - timestamps[key]).total_seconds() < ttl:
                    return cache[key]
                else:
                    del cache[key]
                    del timestamps[key]

            result = func(*args, **kwargs)
            cache[key] = result
            timestamps[key] = now
            return result

        return wrapper

    return decorator


@contextmanager
def db_session_scope():
    """数据库会话上下文管理器"""
    session = db.session
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"数据库操作失败：{e}")
        raise


# ==================== 基础路由 ====================
@app.route('/')
def index():
    """API 首页"""
    return jsonify({
        'message': 'AI Dialogue API',
        'version': '1.0.0',
        'status': 'running'
    })


# ==================== 请求前后钩子 ====================
@app.before_request
def before_request():
    """请求前处理"""
    g.start_time = datetime.now(timezone.utc)
    g.query_cache = query_cache


@app.teardown_request
def teardown_request(exception=None):
    """请求后清理"""
    if exception:
        logger.error(f"请求处理异常：{exception}")

    # 记录请求耗时
    if hasattr(g, 'start_time'):
        duration = (datetime.now(timezone.utc) - g.start_time).total_seconds()
        if duration > 1.0:  # 只记录超过 1 秒的请求
            logger.info(f"请求耗时：{duration:.2f}秒")


# ==================== 全局AgentManager 缓存 ====================
_agent_manager_cache: Dict[int, AgentManager] = {}


def get_agent_manager(user_id: int, settings: UserSetting) -> AgentManager:
    """获取或创建 AgentManager 实例（带缓存）"""
    if user_id in _agent_manager_cache:
        return _agent_manager_cache[user_id]

    agent_manager = AgentManager({
        'api': {
            'api_key': settings.api_key,
            'base_url': settings.base_url,
            'model': settings.model_name,
            'temperature': settings.temperature,
            'max_tokens': settings.max_tokens
        }
    })

    _agent_manager_cache[user_id] = agent_manager
    return agent_manager


def clear_agent_manager_cache(user_id: Optional[int] = None):
    """清除 AgentManager 缓存"""
    if user_id:
        _agent_manager_cache.pop(user_id, None)
    else:
        _agent_manager_cache.clear()


# ==================== 用户设置路由 ====================
@app.route('/api/settings', methods=['GET'])
@login_required
def get_settings():
    """获取用户设置"""
    settings = UserSetting.query.filter_by(user_id=current_user.id).first()
    if not settings:
        # 使用缓存的配置
        default_settings = config_cache.get_config()
        return jsonify(default_settings)

    return jsonify(settings.to_dict())


@app.route('/api/settings', methods=['POST'])
@login_required
def save_settings():
    """保存用户设置"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据不能为空'}), 400

    with db_session_scope():
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()
        if not settings:
            settings = UserSetting(user_id=current_user.id)
            db.session.add(settings)

        updatable_fields = ['api_key', 'base_url', 'model_name', 'temperature', 'max_tokens']
        for field in updatable_fields:
            if field in data:
                setattr(settings, field, data[field])

        # 更新配置文件
        try:
            config = config_cache.get_config()
            if 'api' not in config:
                config['api'] = {}

            config['api'].update({
                'api_key': data.get('api_key', ''),
                'base_url': data.get('base_url', ''),
                'model': data.get('model_name', 'qwen3-max'),
                'temperature': data.get('temperature', 0.7),
                'max_tokens': data.get('max_tokens', 2000)
            })

            with open('config.yaml', 'w', encoding='utf-8') as f:
                yaml.dump(config, f, allow_unicode=True)

            # 使配置缓存失效
            config_cache.invalidate()
        except Exception as e:
            logger.error(f"保存配置文件失败：{e}")
            return jsonify({'error': f'保存配置文件失败：{str(e)}'}), 500

    return jsonify({
        'message': '设置保存成功',
        'settings': settings.to_dict()
    })


# ==================== 测试API路由 ====================
@app.route('/api/test/connection', methods=['POST'])
@login_required
def test_connection():
    """测试 API 连接"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '请求数据不能为空'}), 400

    api_key = data.get('api_key') or getattr(current_user.settings, 'api_key', None)
    base_url = data.get('base_url') or getattr(current_user.settings, 'base_url', None)
    model_name = data.get('model_name') or getattr(current_user.settings, 'model_name', 'qwen3-max')

    if not api_key:
        return jsonify({'success': False, 'message': 'API Key 不能为空'}), 400

    if not base_url:
        return jsonify({'success': False, 'message': 'Base URL 不能为空'}), 400

    try:
        test_client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=10.0,
        )

        completion = test_client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": "你好，请回复'连接正常'"}],
            max_tokens=10,
            temperature=0.1
        )

        if completion.choices and completion.choices[0].message.content:
            return jsonify({
                'success': True,
                'message': f'API 连接测试成功！模型：{model_name}',
                'response': completion.choices[0].message.content.strip()
            })
        else:
            return jsonify({
                'success': False,
                'message': 'API 响应异常'
            }), 400

    except Exception as e:
        error_msg = str(e)

        if "401" in error_msg or "authentication" in error_msg.lower():
            return jsonify({'success': False, 'message': 'API Key 无效或已过期'}), 400
        elif "404" in error_msg:
            return jsonify({'success': False, 'message': 'Base URL 不正确或模型不存在'}), 400
        elif "timeout" in error_msg.lower() or "timed out" in error_msg:
            return jsonify({'success': False, 'message': '连接超时，请检查网络或 API 服务状态'}), 400
        elif "connection" in error_msg.lower():
            return jsonify({'success': False, 'message': '网络连接失败，请检查 Base URL'}), 400
        else:
            return jsonify({'success': False, 'message': f'连接测试失败：{error_msg}'}), 400


# ==================== 用户信息路由 ====================
@app.route('/api/user/profile', methods=['GET'])
@login_required
def get_user_profile():
    """获取用户个人信息"""
    return jsonify({
        'success': True,
        'user': current_user.to_dict()
    })


@app.route('/api/user/profile', methods=['PUT'])
@login_required
def update_user_profile():
    """更新用户个人信息"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': '请求数据不能为空'}), 400

    updatable_fields = ['bio', 'gender']
    for field in updatable_fields:
        if field in data:
            setattr(current_user, field, data[field])

    db.session.commit()
    return jsonify({
        'success': True,
        'message': '用户信息更新成功'
    })


@app.route('/api/user/avatar', methods=['POST'])
@login_required
def upload_avatar():
    """上传用户头像"""
    if 'avatar' not in request.files:
        return jsonify({'success': False, 'error': '没有上传文件'}), 400

    file = request.files['avatar']
    if file.filename == '':
        return jsonify({'success': False, 'error': '没有选择文件'}), 400

    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif')):
        return jsonify({'success': False, 'error': '只支持图片文件 (png, jpg, jpeg, gif)'}), 400

    timestamp = int(datetime.now(timezone.utc).timestamp())
    filename = f"avatar_{current_user.id}_{timestamp}.png"
    avatar_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'avatars')
    os.makedirs(avatar_dir, exist_ok=True)
    filepath = os.path.join(avatar_dir, filename)
    file.save(filepath)

    current_user.avatar = f"/uploads/avatars/{filename}"
    db.session.commit()

    return jsonify({
        'success': True,
        'avatar_url': current_user.avatar,
        'message': '头像上传成功'
    })


@app.route('/uploads/avatars/<filename>')
def serve_user_avatar(filename):
    return send_from_directory('uploads/avatars', filename)


# ==================== 统计路由 ====================
@app.route('/api/user/characters/count', methods=['GET'])
@login_required
def get_character_count():
    """获取用户角色数量"""
    count = Character.query.filter_by(user_id=current_user.id).count()
    return jsonify({'count': count})


@app.route('/api/user/conversations/count', methods=['GET'])
@login_required
def get_conversation_count():
    """获取用户对话数量"""
    count = Conversation.query.filter_by(user_id=current_user.id).count()
    return jsonify({'count': count})


@app.route('/api/user/stats', methods=['GET'])
@login_required
def get_user_stats():
    """获取用户综合统计数据"""
    try:
        character_count = Character.query.filter_by(user_id=current_user.id).count()
        conversation_count = Conversation.query.filter_by(user_id=current_user.id).count()

        now = datetime.now(timezone.utc)
        created_at = current_user.created_at.replace(
            tzinfo=timezone.utc) if current_user.created_at.tzinfo is None else current_user.created_at

        days_since_join = (now - created_at).days
        hours_since_join = int((now - created_at).total_seconds() / 3600)

        active_conversations = Conversation.query.filter_by(
            user_id=current_user.id,
            status='active'
        ).count()

        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
        recent_characters = Character.query.filter(
            Character.user_id == current_user.id,
            Character.created_at >= seven_days_ago
        ).count()

        recent_conversations = Conversation.query.filter(
            Conversation.user_id == current_user.id,
            Conversation.created_at >= seven_days_ago
        ).count()

        total_messages = Message.query.join(Conversation).filter(
            Conversation.user_id == current_user.id
        ).count()

        avg_messages_per_conversation = total_messages / conversation_count if conversation_count > 0 else 0

        stats = {
            'character_count': character_count,
            'conversation_count': conversation_count,
            'active_conversations': active_conversations,
            'days_since_join': max(days_since_join, 1),
            'hours_since_join': max(hours_since_join, 1),
            'recent_activity': {
                'characters_last_7_days': recent_characters,
                'conversations_last_7_days': recent_conversations
            },
            'engagement_metrics': {
                'total_messages': total_messages,
                'avg_messages_per_conversation': round(avg_messages_per_conversation, 1),
                'character_creation_rate': round(recent_characters / 7, 2) if days_since_join >= 7 else round(
                    recent_characters / max(days_since_join, 1), 2)
            }
        }

        return jsonify({
            'success': True,
            'stats': stats
        })

    except Exception as e:
        logger.error(f"获取统计数据失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取统计数据失败：{str(e)}'
        }), 500


# 图表数据路由
@app.route('/api/user/charts', methods=['GET'])
@login_required
def get_user_charts():
    """获取用户图表数据"""
    try:
        days = request.args.get('days', default=7, type=int)
        days = min(max(days, 1), 365)

        n_days_ago = datetime.now(timezone.utc) - timedelta(days=days)

        daily_activity = []
        for i in range(days):
            day_start = n_days_ago + timedelta(days=i)
            day_end = day_start + timedelta(days=1)

            characters_today = Character.query.filter(
                Character.user_id == current_user.id,
                Character.created_at >= day_start,
                Character.created_at < day_end
            ).count()

            conversations_today = Conversation.query.filter(
                Conversation.user_id == current_user.id,
                Conversation.created_at >= day_start,
                Conversation.created_at < day_end
            ).count()

            messages_today = Message.query.join(Conversation).filter(
                Conversation.user_id == current_user.id,
                Message.created_at >= day_start,
                Message.created_at < day_end
            ).count()

            activity_score = characters_today + conversations_today + (messages_today / 10.0)

            daily_activity.append({
                'date': day_start.strftime('%m-%d'),
                'characters': characters_today,
                'conversations': conversations_today,
                'messages': messages_today,
                'activity_score': round(activity_score, 2)
            })

        characters = Character.query.filter_by(user_id=current_user.id).all()

        character_conversation_counts = []
        for character in characters:
            conversation_count = Conversation.query.join(
                Conversation.characters
            ).filter(
                Conversation.user_id == current_user.id,
                Character.id == character.id
            ).count()

            character_conversation_counts.append({
                'character_name': character.name,
                'conversation_count': conversation_count,
                'character_id': character.id
            })

        character_conversation_counts.sort(key=lambda x: x['conversation_count'], reverse=True)
        top_characters = character_conversation_counts[:5]

        character_message_counts = []
        for character in characters:
            message_count = Message.query.filter(
                Message.character_id == character.id
            ).join(Conversation).filter(
                Conversation.user_id == current_user.id
            ).count()

            character_message_counts.append({
                'character_name': character.name,
                'message_count': message_count,
                'character_id': character.id
            })

        character_message_counts.sort(key=lambda x: x['message_count'], reverse=True)
        top_message_characters = character_message_counts[:5]

        conversation_types = Conversation.query.filter_by(user_id=current_user.id).all()
        type_distribution = {
            'user_participated': 0,
            'agent_only': 0
        }

        for conv in conversation_types:
            if conv.conversation_type == 'user_participated':
                type_distribution['user_participated'] += 1
            else:
                type_distribution['agent_only'] += 1

        return jsonify({
            'success': True,
            'charts': {
                'daily_activity': daily_activity,
                'top_characters': top_characters,
                'top_message_characters': top_message_characters,
                'conversation_type_distribution': type_distribution
            }
        })

    except Exception as e:
        logger.error(f"获取图表数据失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取图表数据失败：{str(e)}'
        }), 500


# Token 使用情况
@app.route('/api/user/token-usage', methods=['GET'])
@login_required
def get_token_usage():
    """获取用户 API Token 使用情况"""
    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()

        if not settings or not settings.api_key:
            return jsonify({
                'available': False,
                'used': 0,
                'limit': 10000,
                'remaining': 10000,
                'usage_percentage': 0,
                'last_updated': datetime.now(timezone.utc).isoformat()
            })

        total_messages = Message.query.join(Conversation).filter(
            Conversation.user_id == current_user.id
        ).count()

        estimated_tokens_used = total_messages * 10
        token_limit = 10000
        tokens_remaining = max(0, token_limit - estimated_tokens_used)
        usage_percentage = min(100, (estimated_tokens_used / token_limit) * 100)

        return jsonify({
            'available': True,
            'used': estimated_tokens_used,
            'limit': token_limit,
            'remaining': tokens_remaining,
            'usage_percentage': round(usage_percentage, 2),
            'last_updated': datetime.now(timezone.utc).isoformat(),
            'estimated_based_on_messages': total_messages,
            'tokens_per_message': 10
        })

    except Exception as e:
        logger.error(f"获取 Token 使用情况失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取 Token 使用情况失败：{str(e)}'
        }), 500


# 词云图数据
@app.route('/api/user/wordcloud', methods=['GET'])
@login_required
def get_user_wordcloud():
    """获取用户对话词云数据"""
    try:
        messages = Message.query.join(Conversation).filter(
            Conversation.user_id == current_user.id
        ).all()

        user_messages = UserMessage.query.filter_by(user_id=current_user.id).all()

        all_text = ""
        for msg in messages:
            if msg.content:
                all_text += msg.content + " "

        for msg in user_messages:
            if msg.content:
                all_text += msg.content + " "

        if not all_text.strip():
            return jsonify({
                'success': True,
                'wordcloud': [
                    {'text': '对话', 'value': 10},
                    {'text': '角色', 'value': 8},
                    {'text': '故事', 'value': 6},
                    {'text': '场景', 'value': 5},
                    {'text': '互动', 'value': 4},
                    {'text': '情感', 'value': 3},
                    {'text': '记忆', 'value': 3},
                    {'text': '剧情', 'value': 2},
                    {'text': '发展', 'value': 2},
                    {'text': '参与', 'value': 1}
                ]
            })

        import re
        from collections import Counter

        words = re.findall(r'[\u4e00-\u9fff]{2,}', all_text)
        stop_words = {'这个', '那个', '什么', '怎么', '为什么', '如果', '但是', '然后', '所以', '因为', '可以', '应该', '可能', '一定'}
        filtered_words = [word for word in words if word not in stop_words]

        word_freq = Counter(filtered_words)
        top_words = word_freq.most_common(20)

        wordcloud_data = [{'text': word, 'value': count} for word, count in top_words]

        return jsonify({
            'success': True,
            'wordcloud': wordcloud_data
        })

    except Exception as e:
        logger.error(f"获取词云数据失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取词云数据失败：{str(e)}'
        }), 500


# ==================== 角色管理路由 ====================
# 获取所有角色
@app.route('/api/characters', methods=['GET'])
@login_required
def get_characters():
    characters = Character.query.filter_by(user_id=current_user.id).all()
    return jsonify([character.to_dict() for character in characters])


# 通过角色id获取角色设定
@app.route('/api/characters/<int:character_id>', methods=['GET'])
@login_required
def get_character(character_id):
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    return jsonify(character.to_dict())


# 创建角色
@app.route('/api/characters', methods=['POST'])
@login_required
def create_character():
    """创建新角色"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据不能为空'}), 400

    required_fields = ['name', 'gender', 'description']
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return jsonify({
            'error': f'缺少必填字段：{", ".join(missing_fields)}'
        }), 400

    character = Character(
        user_id=current_user.id,
        name=data['name'],
        gender=data['gender'],
        description=data['description'],
        custom_attributes=json.dumps(data.get('custom_attributes', {})),
        gpt_model=data.get('gpt_model', ''),
        sovits_model=data.get('sovits_model', ''),
        voice_language=data.get('voice_language', '')
    )

    db.session.add(character)
    db.session.commit()

    return jsonify({
        'message': '角色创建成功',
        'character': character.to_dict()
    }), 201


# 更新角色
@app.route('/api/characters/<int:character_id>', methods=['PUT'])
@login_required
def update_character(character_id):
    """更新角色信息"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据不能为空'}), 400

    # 基础字段
    updatable_fields = ['name', 'gender', 'description']
    for field in updatable_fields:
        if field in data:
            setattr(character, field, data[field])

    if 'custom_attributes' in data:
        character.custom_attributes = json.dumps(data['custom_attributes'])

    # 新增：支持角色台词和性格分析字段的更新
    if 'role_dialogue' in data:
        character.role_dialogue = data['role_dialogue']

    if 'personality_by_dialogue' in data:
        character.personality_by_dialogue = data['personality_by_dialogue']

    # 新增：支持 GPT 模型、SoVITS 模型和输出语种的更新
    if 'gpt_model' in data:
        character.gpt_model = data['gpt_model']

    if 'sovits_model' in data:
        character.sovits_model = data['sovits_model']

    if 'voice_language' in data:
        character.voice_language = data['voice_language']

    character.updated_at = datetime.now(timezone.utc)
    db.session.commit()

    return jsonify({
        'message': '角色更新成功',
        'character': character.to_dict()
    })


# 删除角色
@app.route('/api/characters/<int:character_id>', methods=['DELETE'])
@login_required
def delete_character(character_id):
    """删除角色"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    db.session.delete(character)
    db.session.commit()

    return jsonify({
        'message': '角色删除成功',
        'character_id': character_id
    })


# 上传角色头像
@app.route('/api/characters/<int:character_id>/avatar', methods=['POST'])
@login_required
def upload_character_avatar(character_id):
    """上传角色头像"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    if 'avatar' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400

    file = request.files['avatar']
    if file.filename == '':
        return jsonify({'error': '没有选择文件'}), 400

    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif')):
        return jsonify({'error': '只支持图片文件 (png, jpg, jpeg, gif)'}), 400

    timestamp = int(datetime.now(timezone.utc).timestamp())
    filename = f"character_{character_id}_{timestamp}.png"
    avatar_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'characters')
    os.makedirs(avatar_dir, exist_ok=True)
    filepath = os.path.join(avatar_dir, filename)
    file.save(filepath)

    character.avatar = f"/uploads/characters/{filename}"
    db.session.commit()

    return jsonify({
        'success': True,
        'avatar_url': character.avatar,
        'message': '角色头像上传成功'
    })


# 为角色头像创建静态链接
@app.route('/uploads/characters/<filename>')
def serve_characters_avatar(filename):
    """提供角色头像静态文件访问"""
    return send_from_directory('uploads/characters', filename)


# ==================== 角色台词训练 ====================
# 文件读取优化
def read_file_content(file, file_extension):
    """读取不同格式的文件内容"""
    try:
        if file_extension == '.txt':
            return file.read().decode('utf-8')

        elif file_extension == '.pdf':
            try:
                import PyPDF2
                pdf_reader = PyPDF2.PdfReader(file)
                text = ''
                for page in pdf_reader.pages:
                    text += page.extract_text()
                return text
            except ImportError:
                return "[PDF 文件内容，需要安装 PyPDF2 库] 请安装：pip install PyPDF2"

        elif file_extension in ['.doc', '.docx']:
            try:
                import docx
                doc = docx.Document(file)
                text = ''
                for paragraph in doc.paragraphs:
                    text += paragraph.text + '\n'
                return text
            except ImportError:
                return "[Word 文档内容，需要安装 python-docx 库] 请安装：pip install python-docx"

        elif file_extension == '.epub':
            try:
                import ebooklib
                from ebooklib import epub
                from bs4 import BeautifulSoup

                book = epub.read_epub(file)
                text = ''

                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        soup = BeautifulSoup(item.get_content(), 'html.parser')
                        text += soup.get_text() + '\n'

                return text
            except ImportError:
                return "[EPUB 文件内容，需要安装 ebooklib 和 beautifulsoup4 库] 请安装：pip install ebooklib beautifulsoup4"

        else:
            return f"[不支持的文件格式：{file_extension}]"

    except Exception as e:
        logger.error(f"读取文件失败：{e}")
        return f"[读取文件失败：{str(e)}]"


@app.route('/api/characters/<int:character_id>/train-dialogue', methods=['POST'])
@login_required
# 台词训练功能
def train_character_dialogue(character_id):
    """从文本资料或文件中提取角色台词和性格"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()
        if not settings or not settings.api_key:
            return jsonify({'error': '请先配置 API 密钥'}), 400

        if 'file' in request.files:
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': '没有选择文件'}), 400

            valid_extensions = ['.txt', '.doc', '.docx', '.pdf', '.epub']
            file_extension = os.path.splitext(file.filename)[1].lower()

            if file_extension not in valid_extensions:
                return jsonify({
                    'error': f'不支持的文件格式，请上传 {", ".join(valid_extensions)} 格式的文件'
                }), 400

            text_data = read_file_content(file, file_extension)

        elif request.is_json:
            data = request.get_json()
            if not data or not data.get('text_data'):
                return jsonify({'error': '请提供文本资料或上传文件'}), 400
            text_data = data['text_data']
        else:
            return jsonify({'error': '请提供文本资料或上传文件'}), 400

        if not text_data or len(text_data.strip()) < 10:
            return jsonify({'error': '文本内容太短，请提供更多内容'}), 400

        agent_manager = get_agent_manager(user_id=current_user.id, settings=settings)

        # 为了防止过长，设置提取的文本最大长度为8w，自动截取
        analysis_result = agent_manager.extract_character_dialogue_and_personality(
            conversation_text=text_data[:80000],
            character_name=character.name
        )

        # 批量更新数据库
        extracted_dialogues = analysis_result.get('extracted_dialogues', [])
        role_dialogue_text = "\n".join(extracted_dialogues) if extracted_dialogues else ""
        character.role_dialogue = role_dialogue_text

        personality_analysis = analysis_result.get('personality_analysis', {})
        summary = analysis_result.get('summary', '')

        personality_parts = []
        if summary:
            personality_parts.append(summary)

        traits = personality_analysis.get('traits', [])
        if traits:
            personality_parts.append(f"性格特征：{', '.join(traits)}")

        speaking_style = personality_analysis.get('speaking_style', '')
        if speaking_style:
            personality_parts.append(f"说话风格：{speaking_style}")

        emotional_patterns = personality_analysis.get('emotional_patterns', [])
        if emotional_patterns:
            personality_parts.append(f"情感模式：{', '.join(emotional_patterns)}")

        relationships = personality_analysis.get('relationships', [])
        if relationships:
            personality_parts.append(f"人际关系：{', '.join(relationships)}")

        key_memories = personality_analysis.get('key_memories', [])
        if key_memories:
            personality_parts.append(f"关键记忆：{', '.join(key_memories)}")

        personality_text = "\n".join(personality_parts) if personality_parts else ""
        character.personality_by_dialogue = personality_text

        character.updated_at = datetime.now(timezone.utc)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '角色台词训练成功',
            'data': {
                'character_name': character.name,
                'extracted_dialogues': analysis_result.get('extracted_dialogues', []),
                'personality_analysis': analysis_result.get('personality_analysis', {}),
                'summary': analysis_result.get('summary', '')
            }
        })

    except Exception as e:
        logger.error(f"提取失败：{e}")
        return jsonify({'error': f'提取失败：{str(e)}'}), 500


# ==================== 角色导出/导入 ====================
@app.route('/api/characters/<int:character_id>/export', methods=['GET'])
@login_required
def export_character(character_id):
    """导出角色数据"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'error': '角色不存在或无权访问'}), 404

    try:
        character_data = character.to_dict()

        avatar_base64 = None
        if character.avatar and character.avatar.startswith('/uploads/characters/'):
            avatar_filename = character.avatar.split('/')[-1]
            avatar_path = os.path.join(app.config['UPLOAD_FOLDER'], 'characters', avatar_filename)

            if os.path.exists(avatar_path):
                import base64
                with open(avatar_path, 'rb') as f:
                    avatar_bytes = f.read()
                    avatar_base64 = base64.b64encode(avatar_bytes).decode('utf-8')

        export_data = {
            'character': character_data,
            'avatar_base64': avatar_base64,
            'avatar_filename': character.avatar.split('/')[-1] if character.avatar else None,
            'export_version': '1.0',
            'export_date': datetime.now(timezone.utc).isoformat(),
            'platform': 'AI Dialogue Platform'
        }

        return jsonify({
            'success': True,
            'message': '角色导出数据生成成功',
            'export_data': export_data,
            'download_filename': f"character_{character.name}_{character_id}.json"
        })

    except Exception as e:
        logger.error(f"导出失败：{e}")
        return jsonify({'error': f'导出失败：{str(e)}'}), 500


@app.route('/api/characters/import', methods=['POST'])
@login_required
def import_character():
    """导入角色数据"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据不能为空'}), 400

    try:
        if 'character' not in data:
            return jsonify({'error': '无效的导出数据格式'}), 400

        character_data = data['character']

        required_fields = ['name', 'gender', 'description']
        missing_fields = [field for field in required_fields if field not in character_data]
        if missing_fields:
            return jsonify({
                'error': f'缺少必填字段：{", ".join(missing_fields)}'
            }), 400

        existing_character = Character.query.filter_by(
            user_id=current_user.id,
            name=character_data['name']
        ).first()

        if existing_character:
            return jsonify({'error': f'角色名 "{character_data["name"]}" 已存在'}), 400

        new_character = Character(
            user_id=current_user.id,
            name=character_data['name'],
            gender=character_data['gender'],
            description=character_data['description'],
            custom_attributes=json.dumps(character_data.get('custom_attributes', {})),
            role_dialogue=character_data.get('role_dialogue', ''),
            personality_by_dialogue=character_data.get('personality_by_dialogue', '')
        )

        db.session.add(new_character)
        db.session.flush()

        avatar_base64 = data.get('avatar_base64')
        if avatar_base64:
            try:
                import base64
                avatar_bytes = base64.b64decode(avatar_base64)

                timestamp = int(datetime.now(timezone.utc).timestamp())
                filename = f"character_{new_character.id}_{timestamp}.png"
                avatar_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'characters')
                os.makedirs(avatar_dir, exist_ok=True)
                filepath = os.path.join(avatar_dir, filename)

                with open(filepath, 'wb') as f:
                    f.write(avatar_bytes)

                new_character.avatar = f"/uploads/characters/{filename}"

            except Exception as e:
                logger.warning(f"头像导入失败：{e}")

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '角色导入成功',
            'character': new_character.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"导入失败：{e}")
        return jsonify({'error': f'导入失败：{str(e)}'}), 500


# ==================== 对话管理路由 ====================
@app.route('/api/conversations', methods=['GET'])
@login_required
def get_conversations():
    """获取用户的所有对话"""
    conversations = Conversation.query.filter_by(user_id=current_user.id).all()
    return jsonify([conversation.to_dict() for conversation in conversations])


@app.route('/api/conversations/<int:conversation_id>', methods=['GET'])
@login_required
def get_conversation(conversation_id):
    """获取特定对话详情"""
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=current_user.id).first()

    if not conversation:
        return jsonify({'error': '对话不存在或无权访问'}), 404

    # 批量查询消息
    messages = Message.query.filter_by(conversation_id=conversation_id).order_by('order').all()

    result = conversation.to_dict()
    result['messages'] = [message.to_dict() for message in messages]

    return jsonify(result)


@app.route('/api/conversations', methods=['POST'])
@login_required
def create_conversation():
    """创建新对话"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据不能为空'}), 400

    required_fields = ['title', 'background', 'initial_scene', 'character_ids', 'conversation_type']
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return jsonify({
            'error': f'缺少必填字段：{", ".join(missing_fields)}'
        }), 400

    # 批量验证角色
    character_ids = data['character_ids']
    characters = Character.query.filter(
        Character.id.in_(character_ids),
        Character.user_id == current_user.id
    ).all()

    if len(characters) != len(character_ids):
        return jsonify({'error': '部分角色不存在或无权访问'}), 400

    player_role = None
    if data['conversation_type'] == 'user_participated':
        if 'player_role_id' not in data:
            return jsonify({'error': '用户参与模式必须选择扮演角色'}), 400

        player_role = Character.query.filter_by(
            id=data['player_role_id'],
            user_id=current_user.id
        ).first()

        if not player_role:
            return jsonify({'error': '选择的扮演角色不存在或无权访问'}), 400

    # 创建对话对象
    conversation = Conversation(
        user_id=current_user.id,
        title=data['title'],
        background=data['background'],
        initial_scene=data['initial_scene'],
        final_scene=data.get('final_scene'),
        status='active',
        conversation_type=data['conversation_type'],
        user_participation=(data['conversation_type'] == 'user_participated'),
        player_role_id=data.get('player_role_id') if player_role else None,
        max_rounds=data.get('max_rounds', 10)
    )

    # 批量添加关联角色
    conversation.characters.extend(characters)

    # 批量添加消息
    initial_message = Message(
        conversation=conversation,
        role='narrator',
        content=data['initial_scene'],
        order=0
    )

    db.session.add(conversation)
    db.session.add(initial_message)
    db.session.commit()

    return jsonify({
        'message': '对话创建成功',
        'conversation': conversation.to_dict()
    }), 201


# 对话-用户消息路由
@app.route('/api/conversations/<int:conversation_id>/user_message', methods=['POST'])
@login_required
def send_user_message(conversation_id):
    """发送用户消息"""
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=current_user.id).first()

    if not conversation:
        return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

    if conversation.status != 'active':
        return jsonify({'success': False, 'error': '对话未激活'}), 400

    data = request.get_json()
    if not data or not data.get('content'):
        return jsonify({'success': False, 'error': '消息内容不能为空'}), 400

    # 使用子查询获取最大 order
    from sqlalchemy import func
    max_order = db.session.query(func.max(Message.order)).filter_by(
        conversation_id=conversation_id
    ).scalar() or -1

    current_order = max_order + 1

    try:
        # 批量保存消息
        message = Message(
            conversation_id=conversation_id,
            role='user',
            content=data['content'],
            order=current_order
        )

        user_message = UserMessage(
            conversation_id=conversation_id,
            user_id=current_user.id,
            content=data['content'],
            order=current_order
        )

        db.session.add(message)
        db.session.add(user_message)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '用户消息发送成功',
            'user_message': message.to_dict(),
            'order': current_order
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"发送用户消息失败：{e}")
        return jsonify({'success': False, 'error': f'发送失败：{str(e)}'}), 500


@app.route('/api/conversations/<int:conversation_id>/user_messages', methods=['GET'])
@login_required
def get_user_messages(conversation_id):
    """获取对话中的用户消息"""
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=current_user.id).first()

    if not conversation:
        return jsonify({'error': '对话不存在或无权访问'}), 404

    messages = UserMessage.query.filter_by(conversation_id=conversation_id).order_by('order').all()

    return jsonify([message.to_dict() for message in messages])


# 对话推进轮询模式 API

@app.route('/api/conversations/<int:conversation_id>/advance/prepare', methods=['POST'])
@login_required
def advance_conversation_prepare(conversation_id):
    """准备对话推进任务，返回 task_id 和角色列表"""
    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=current_user.id
    ).first()

    if not conversation:
        return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

    if conversation.status == 'completed':
        return jsonify({'success': False, 'error': '对话已结束，无法继续推进'}), 400

    settings = UserSetting.query.filter_by(user_id=current_user.id).first()
    if not settings or not settings.api_key:
        return jsonify({'success': False, 'error': '请先配置 API 密钥'}), 400

    # 获取用户输入
    data = request.get_json() or {}
    user_input = data.get('user_input')

    # 处理 user_input 为 null 的情况（自由对话模式）
    if user_input is None:
        user_input = ''
    else:
        user_input = user_input.strip()

    # 用户参与类型：如果提供了输入则必须有内容，但允许空输入的自由对话模式
    # 即：用户点击"不参与自由对话"按钮时，user_input 为 null，转换为空字符串后允许继续
    if conversation.conversation_type == 'user_participated':
        # 检查是否是显式提供了空字符串（用户输入了空白内容）
        if data.get('user_input') is not None and not user_input:
            return jsonify({'success': False, 'error': '用户输入内容不能为空'}), 400

    # 生成 task_id

    task_id = str(uuid.uuid4())

    # 获取角色列表
    characters = conversation.characters
    character_list = list(characters)
    character_agents = []
    character_name_to_id = {}
    character_id_to_avatar = {}  # 保存角色 ID 到头像的映射

    agent_manager = get_agent_manager(current_user.id, settings)
    for char in character_list:
        agent = RoleAgent(char.to_dict(), agent_manager)
        character_agents.append(agent)
        character_name_to_id[char.name] = char.id
        character_id_to_avatar[char.id] = char.avatar

    # 随机化角色顺序
    random_character_agents = character_agents.copy()
    random.shuffle(random_character_agents)

    # 获取上一轮对话上下文
    last_narrator_message = Message.query.filter_by(
        conversation_id=conversation_id,
        role='narrator'
    ).order_by(Message.order.desc()).first()

    messages = Message.query.filter_by(conversation_id=conversation_id).order_by(Message.order.asc()).all()
    character_ids = [msg.character_id for msg in messages if msg.character_id and msg.character_id > 0]
    characters_map = {}
    if character_ids:
        chars = Character.query.filter(Character.id.in_(character_ids)).all()
        characters_map = {char.id: char for char in chars}

    last_round_messages = []
    if last_narrator_message:
        last_round_start_order = last_narrator_message.order - 1
        last_round_messages = Message.query.filter(
            Message.conversation_id == conversation_id,
            Message.order >= last_round_start_order,
            Message.order <= last_narrator_message.order
        ).order_by(Message.order.asc()).all()

    last_round_dialogue = []
    for msg in last_round_messages:
        if msg.role == 'character':
            char_name = characters_map.get(msg.character_id,
                                           '未知角色').name if msg.character_id in characters_map else '未知角色'
            last_round_dialogue.append(f"{char_name}说：{msg.content}")
        elif msg.role == 'user':
            last_round_dialogue.append(f"用户说：{msg.content}")

    len_last_dialogue = 2 * (len(character_agents) + 1)
    last_round_dialogue = last_round_dialogue[-len_last_dialogue:] if len(
        last_round_dialogue) > len_last_dialogue else last_round_dialogue
    last_round_context = "\n".join(last_round_dialogue)

    # 构建记忆文本
    recent_messages = messages[-20:] if len(messages) > 20 else messages
    recent_messages_str = ";\n".join([
        f"{'用户' if msg.role == 'user' else '旁白' if msg.role == 'narrator' else characters_map.get(msg.character_id, '未知角色').name if msg.character_id in characters_map else '未知角色'}: "
        f"{(msg.content or '')}"
        for msg in recent_messages
    ])

    # 收集角色个性
    character_personalities = "\n".join([agent.get_personality_summary() for agent in character_agents])

    # 存储任务
    conversation_task_cache.create_task(task_id, conversation_id, current_user.id, user_input)
    conversation_task_cache.update_task(task_id, {
        'background': conversation.background,
        'current_scene': last_narrator_message.content if last_narrator_message else conversation.initial_scene,
        'character_agents': random_character_agents,
        'character_name_to_id': character_name_to_id,
        'last_round_context': last_round_context,
        'memory_text': recent_messages_str,
        'character_personalities': character_personalities,
        'player_role_info': conversation.player_role.to_dict() if conversation.conversation_type == 'user_participated' and conversation.player_role else None,
        'settings': settings,
        'agent_manager': agent_manager,
        'max_rounds': conversation.max_rounds if hasattr(conversation, 'max_rounds') else 10,
        'final_scene': conversation.final_scene if hasattr(conversation, 'final_scene') else None,
        'status': 'ready'
    })

    # 返回角色列表供前端显示（包含头像信息）
    character_list_data = [{
        'id': character_name_to_id.get(agent.name),
        'name': agent.name,
        'avatar': character_id_to_avatar.get(character_name_to_id.get(agent.name))
    } for agent in random_character_agents]

    return jsonify({
        'success': True,
        'task_id': task_id,
        'characters': character_list_data,
        'user_input': user_input
    })


@app.route('/api/conversations/<int:conversation_id>/advance/status', methods=['GET'])
@login_required
def advance_conversation_status(conversation_id):
    """获取任务状态"""
    task_id = request.args.get('task_id')
    if not task_id:
        return jsonify({'success': False, 'error': '缺少 task_id'}), 400

    task = conversation_task_cache.get_task(task_id)
    if not task:
        return jsonify({'success': False, 'error': '任务不存在或已过期'}), 404

    if task['conversation_id'] != conversation_id:
        return jsonify({'success': False, 'error': 'task_id 与对话 ID 不匹配'}), 400

    # 返回当前状态
    return jsonify({
        'success': True,
        'status': task['status'],
        'current_step': task['current_step'],
        'generated_messages': task['generated_messages'],
        'scene_text': task['scene_text'],
        'error': task['error']
    })


@app.route('/api/conversations/<int:conversation_id>/advance/execute', methods=['POST'])
@login_required
def advance_conversation_execute(conversation_id):
    """执行一步生成（生成一个角色回复或场景）"""
    task_id = request.args.get('task_id')
    if not task_id:
        return jsonify({'success': False, 'error': '缺少 task_id'}), 400

    task = conversation_task_cache.get_task(task_id)
    if not task:
        return jsonify({'success': False, 'error': '任务不存在或已过期'}), 404

    if task['conversation_id'] != conversation_id:
        return jsonify({'success': False, 'error': 'task_id 与对话 ID 不匹配'}), 400

    if task['status'] == 'completed':
        return jsonify({'success': False, 'error': '任务已完成'}), 400

    if task['status'] == 'error':
        return jsonify({'success': False, 'error': f'任务执行失败：{task["error"]}'}), 500

    settings = task['settings']
    agent_manager = task['agent_manager']
    character_agents = task['character_agents']
    character_name_to_id = task['character_name_to_id']
    current_step = task['current_step']

    # 如果当前步骤小于角色数量，生成角色回复
    if current_step < len(character_agents):
        agent = character_agents[current_step]
        character_id = character_name_to_id.get(agent.name)

        # 构建情境
        character_situation_parts = [f"当前场景：{task['current_scene']}"]
        if task['player_role_info']:
            character_situation_parts.append(f"用户（扮演{task['player_role_info']['name']}）说：{task['user_input']}")
        else:
            character_situation_parts.append(f"用户说：{task['user_input']}")

        if task['last_round_context']:
            character_situation_parts.append(f"\n最近对话：\n{task['last_round_context']}")

        # 添加当前轮次其他角色已说的内容
        for i in range(current_step):
            prev_msg = task['generated_messages'][i]
            character_situation_parts.append(f"{prev_msg['character_name']}说：{prev_msg['content']}")

        character_situation = "\n".join(character_situation_parts)

        # 生成回复
        response = agent.get_response(
            background=task['background'],
            situation=character_situation,
            memory=task['memory_text'],
            player_role_info=task['player_role_info'],
            character_personalities=task['character_personalities']
        )

        import datetime
        message_data = {
            'role': 'character',
            'character_id': character_id,
            'character_name': agent.name,
            'action': response['action'],
            'content': response['words'],
            'created_at': datetime.datetime.utcnow().isoformat() + 'Z',
            'id': -1  # 临时 ID，前端会使用这个 ID 渲染，保存后会被真实 ID 替换
        }

        task['generated_messages'].append(message_data)
        task['current_step'] = current_step + 1

        return jsonify({
            'success': True,
            'type': 'character_reply',
            'message': message_data,
            'next_step': task['current_step'],
            'completed': False
        })

    # 所有角色回复完成，生成场景
    elif current_step == len(character_agents):
        dialogue_engine = DialogueEngine(agent_manager)

        # 构建互动文本
        new_interactions_text = "\n".join(
            f"{msg['character_name']}说：{msg['content']}" for msg in task['generated_messages']
        )

        # 获取场景数
        from sqlalchemy import func
        narrator_count = db.session.query(func.count(Message.id)).filter_by(
            conversation_id=conversation_id,
            role='narrator'
        ).scalar() or 0
        current_scene_number = narrator_count - 1

        # 从 task 中获取 max_rounds（在 prepare 时存储）
        total_scenes = task.get('max_rounds', 10)

        # 从 task 中获取 final_scene（在 prepare 时存储）
        final_scene = task.get('final_scene')

        scene_generation_context = f"当前场景：{task['current_scene']}\n互动内容：\n{new_interactions_text}"

        new_scene = dialogue_engine.create_scene(
            background=task['background'],
            current_scene=scene_generation_context,
            interactions=new_interactions_text,
            scene_number=current_scene_number,
            total_scenes=total_scenes,
            final_scene=final_scene,
            player_role_info=task['player_role_info'],
            character_personalities=task['character_personalities']
        )

        task['scene_text'] = new_scene
        task['current_step'] = current_step + 1
        task['status'] = 'completed'

        return jsonify({
            'success': True,
            'type': 'scene',
            'scene': new_scene,
            'completed': True
        })

    else:
        return jsonify({'success': False, 'error': '任务状态异常'}), 500


@app.route('/api/conversations/<int:conversation_id>/advance/complete', methods=['POST'])
@login_required
def advance_conversation_complete(conversation_id):
    """完成对话推进，保存到数据库"""
    task_id = request.args.get('task_id')
    if not task_id:
        return jsonify({'success': False, 'error': '缺少 task_id'}), 400

    task = conversation_task_cache.get_task(task_id)
    if not task:
        return jsonify({'success': False, 'error': '任务不存在或已过期'}), 404

    if task['conversation_id'] != conversation_id:
        return jsonify({'success': False, 'error': 'task_id 与对话 ID 不匹配'}), 400

    if task['status'] != 'completed':
        return jsonify({'success': False, 'error': '任务尚未完成'}), 400

    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=current_user.id
    ).first()

    # 使用 SQLAlchemy func 获取消息总数
    from sqlalchemy import func
    order_counter = db.session.query(func.count(Message.id)).filter_by(
        conversation_id=conversation_id
    ).scalar() or 0

    whole_messages = []

    # 保存用户消息（如果是用户参与模式）
    if conversation.conversation_type == 'user_participated' and task['user_input']:
        order_counter += 1
        user_message = Message(
            conversation_id=conversation_id,
            role='user',
            content=task['user_input'],
            order=order_counter
        )
        whole_messages.append(user_message)

        user_msg_record = UserMessage(
            conversation_id=conversation_id,
            user_id=current_user.id,
            content=task['user_input'],
            order=order_counter
        )
        db.session.add(user_msg_record)

    # 保存角色消息
    for msg_data in task['generated_messages']:
        order_counter += 1
        agent_message = Message(
            conversation_id=conversation_id,
            role='character',
            character_id=msg_data['character_id'],
            action=msg_data['action'],
            content=msg_data['content'],
            order=order_counter
        )
        whole_messages.append(agent_message)

    # 保存场景消息
    order_counter += 1
    scene_message = Message(
        conversation_id=conversation_id,
        role='narrator',
        content=task['scene_text'],
        order=order_counter
    )
    whole_messages.append(scene_message)

    # 更新对话
    conversation.updated_at = datetime.now(timezone.utc)

    # 批量保存
    db.session.add_all(whole_messages)
    db.session.commit()

    # 清理任务缓存
    conversation_task_cache.update_task(task_id, {})  # 标记为可清理

    return jsonify({
        'success': True,
        'message': '对话推进成功',
        'messages': [msg.to_dict() for msg in whole_messages]
    })


# 推进对话
@app.route('/api/conversations/<int:conversation_id>/advance', methods=['POST'])
@login_required
def advance_conversation(conversation_id):
    """推进对话（性能优化版本）"""
    # ========== 1.初始化对话设置 ==========
    # 批量查询对话和设置
    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=current_user.id
    ).first()

    if not conversation:
        return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

    if conversation.status == 'completed':
        return jsonify({'success': False, 'error': '对话已结束，无法继续推进'}), 400

    settings = UserSetting.query.filter_by(user_id=current_user.id).first()
    if not settings or not settings.api_key:
        return jsonify({'success': False, 'error': '请先配置 API 密钥'}), 400

    # 使用缓存的 AgentManager
    agent_manager = get_agent_manager(current_user.id, settings)

    # ========== 2.对话恢复（批量查询优化） ==========
    # 单次查询获取最后一条 narrator 消息
    last_narrator_message = Message.query.filter_by(
        conversation_id=conversation_id,
        role='narrator'
    ).order_by(Message.order.desc()).first()

    background = conversation.background
    current_scene = last_narrator_message.content if last_narrator_message else conversation.initial_scene

    # 使用聚合查询获取场景数
    from sqlalchemy import func
    narrator_count = db.session.query(func.count(Message.id)).filter_by(
        conversation_id=conversation_id,
        role='narrator'
    ).scalar() or 0

    current_scene_number = narrator_count - 1 if last_narrator_message else 0
    total_scenes = conversation.max_rounds if hasattr(conversation, 'max_rounds') else 10

    # ========== 3.批量查询角色和消息 ==========
    # 批量查询角色
    characters = conversation.characters
    character_list = list(characters)

    # 创建角色 Agent（使用列表推导式）
    character_agents = [RoleAgent(char.to_dict(), agent_manager) for char in character_list]
    character_name_to_id = {char.name: char.id for char in character_list}

    # 随机化角色回应顺序
    random_character_agents = character_agents.copy()
    random.shuffle(random_character_agents)

    # 批量查询消息（单次查询）
    messages = Message.query.filter_by(
        conversation_id=conversation_id
    ).order_by(Message.order.asc()).all()

    # 批量查询 Character（使用 IN 查询）
    character_ids = [msg.character_id for msg in messages if msg.character_id and msg.character_id > 0]
    characters_map = {}
    if character_ids:
        chars = Character.query.filter(Character.id.in_(character_ids)).all()
        characters_map = {char.id: char for char in chars}

    # 构建记忆文本（限制消息数量）
    recent_messages = messages[-20:] if len(messages) > 20 else messages
    recent_messages_str = ";\n".join([
        f"{'用户' if msg.role == 'user' else '旁白' if msg.role == 'narrator' else characters_map.get(msg.character_id, '未知角色').name if msg.character_id in characters_map else '未知角色'}: "
        f"{(msg.content or '')}"
        for msg in recent_messages
    ])

    # 使用缓存的记忆提取
    # memory_text = agent_manager.extract_conversation_memories(recent_messages_str)
    memory_text = recent_messages_str
    logger.info(f"记忆提取完成")

    # ========== 4.准备对话推进 ==========
    whole_messages = []

    # 使用聚合查询获取消息总数
    order_counter = db.session.query(func.count(Message.id)).filter_by(
        conversation_id=conversation_id
    ).scalar() or 0

    # 获取用户扮演角色信息
    player_role_info = None
    if conversation.conversation_type == 'user_participated' and conversation.player_role:
        player_role_info = conversation.player_role.to_dict()

    # 批量查询上一轮对话
    last_round_messages = []
    if last_narrator_message:
        last_round_start_order = last_narrator_message.order - 1
        last_round_messages = Message.query.filter(
            Message.conversation_id == conversation_id,
            Message.order >= last_round_start_order,
            Message.order <= last_narrator_message.order
        ).order_by(Message.order.asc()).all()

    # 格式化上一轮对话
    last_round_dialogue = []
    len_last_dialogue = 2 * (len(character_agents) + 1)
    for msg in last_round_messages:
        if msg.role == 'character':
            char_name = characters_map.get(msg.character_id,
                                           '未知角色').name if msg.character_id in characters_map else '未知角色'
            last_round_dialogue.append(f"{char_name}说：{msg.content}")
        elif msg.role == 'user':
            last_round_dialogue.append(f"用户说：{msg.content}")
    last_round_dialogue = last_round_dialogue[-len_last_dialogue:] if len(
        last_round_dialogue) > len_last_dialogue else last_round_dialogue
    last_round_context = "\n".join(last_round_dialogue)

    # 获取用户输入
    data = request.get_json() or {}
    user_input = data.get('user_input')

    # 处理 user_input 为 null 的情况（自由对话模式）
    if user_input is None:
        user_input = ''
    else:
        user_input = user_input.strip()

    # 用户参与类型：如果提供了输入则必须有内容，但允许空输入的自由对话模式
    # 即：用户点击"不参与自由对话"按钮时，user_input 为 null，转换为空字符串后允许继续
    if conversation.conversation_type == 'user_participated':
        if data.get('user_input') is not None and not user_input:
            return jsonify({'success': False, 'error': '用户输入内容不能为空'}), 400

    # ========== 5.批量收集角色个性 ==========
    character_personalities = "\n".join([agent.get_personality_summary() for agent in character_agents])

    # ========== 6.对话进行 ==========
    dialogue_engine = DialogueEngine(agent_manager)
    current_round_responses = []

    # ******************** A:用户参与类型 ********************
    if conversation.conversation_type == 'user_participated' and user_input:
        # 保存用户消息
        order_counter += 1
        user_message = Message(
            conversation_id=conversation_id,
            role='user',
            content=user_input,
            order=order_counter
        )
        whole_messages.append(user_message)

        user_msg_record = UserMessage(
            conversation_id=conversation_id,
            user_id=current_user.id,
            content=user_input,
            order=order_counter
        )
        db.session.add(user_msg_record)

        # 构建增强背景
        enhanced_background = background
        if player_role_info:
            enhanced_background += f"。注意：用户正在扮演角色【{player_role_info['name']}】，他刚才说：'{user_input}'。"

        # 批量生成角色回应
        for agent in random_character_agents:
            character_id = character_name_to_id.get(agent.name)

            # 构建 situation（使用 f-string 拼接）
            character_situation_parts = [f"当前场景：{current_scene}"]
            if player_role_info:
                character_situation_parts.append(f"用户（扮演{player_role_info['name']}）说：{user_input}")
            else:
                character_situation_parts.append(f"用户说：{user_input}")

            if last_round_context:
                character_situation_parts.append(f"\n最近对话：\n{last_round_context}")

            if current_round_responses:
                character_situation_parts.append(f"\n当前轮次其他角色已说：\n" + "\n".join(
                    f"{resp['character_name']}说：{resp['content']}" for resp in current_round_responses
                ))

            character_situation = "\n".join(character_situation_parts)

            # 生成回复
            response = agent.get_response(
                background=enhanced_background,
                situation=character_situation,
                memory=memory_text,
                player_role_info=player_role_info,
                character_personalities=character_personalities
            )

            # 添加到消息列表
            order_counter += 1
            agent_message = Message(
                conversation_id=conversation_id,
                role='character',
                character_id=character_id,
                action=response['action'],
                content=response['words'],
                order=order_counter
            )
            whole_messages.append(agent_message)
            current_round_responses.append({
                'character_name': agent.name,
                'content': response['words']
            })

        # 生成下一幕场景
        new_interactions_text = f"用户（扮演{player_role_info['name']}）说：{user_input}\n" if player_role_info else f"用户说：{user_input}\n"
        new_interactions_text += "\n".join(
            f"{resp['character_name']}说：{resp['content']}" for resp in current_round_responses)

        scene_generation_context = f"当前场景：{current_scene}\n互动内容：\n{new_interactions_text}"
        if last_round_context:
            scene_generation_context += f"\n上一轮对话：\n{last_round_context}"

        new_scene, summary = dialogue_engine.create_scene(
            background=enhanced_background,
            current_scene=scene_generation_context,
            interactions=new_interactions_text,
            scene_number=current_scene_number,
            total_scenes=total_scenes,
            final_scene=conversation.final_scene,
            player_role_info=player_role_info,
            character_personalities=character_personalities
        )

        # 添加场景消息
        order_counter += 1
        scene_message = Message(
            conversation_id=conversation_id,
            role='narrator',
            content=new_scene,
            action=summary,
            order=order_counter
        )
        whole_messages.append(scene_message)

    # ******************** B:Agent 自由对话类型 ********************
    else:
        for agent in random_character_agents:
            character_id = character_name_to_id.get(agent.name)

            character_situation_parts = [f"当前场景：{current_scene}"]

            if last_round_context:
                character_situation_parts.append(f"\n上一轮对话：\n{last_round_context}")

            if current_round_responses:
                character_situation_parts.append(f"\n当前轮次其他角色已说：\n" + "\n".join(
                    f"{resp['character_name']}说：{resp['content']}" for resp in current_round_responses
                ))

            character_situation = "\n".join(character_situation_parts)

            response = agent.get_response(
                background=background,
                situation=character_situation,
                memory=memory_text,
                character_personalities=character_personalities
            )

            order_counter += 1
            agent_message = Message(
                conversation_id=conversation_id,
                role='character',
                character_id=character_id,
                action=response['action'],
                content=response['words'],
                order=order_counter
            )
            whole_messages.append(agent_message)
            current_round_responses.append({
                'character_name': agent.name,
                'content': response['words']
            })

        # 生成场景
        new_interactions_text = "\n".join(
            f"{resp['character_name']}说：{resp['content']}" for resp in current_round_responses
        )

        scene_generation_context = f"当前场景：{current_scene}\n互动内容：\n{new_interactions_text}"

        new_scene, summary = dialogue_engine.create_scene(
            background=background,
            current_scene=scene_generation_context,
            interactions=new_interactions_text,
            scene_number=current_scene_number,
            total_scenes=total_scenes,
            final_scene=conversation.final_scene,
            character_personalities=character_personalities
        )

        order_counter += 1
        scene_message = Message(
            conversation_id=conversation_id,
            role='narrator',
            content=new_scene,
            action=summary,
            order=order_counter
        )
        whole_messages.append(scene_message)

    # ========== 7.批量更新数据库 ==========
    conversation.updated_at = datetime.now(timezone.utc)
    if hasattr(conversation, 'current_round'):
        conversation.current_round = current_scene_number + 1

    # 检查是否到达结束场景
    is_final = False
    if conversation.final_scene:
        if conversation.final_scene.lower() in new_scene.lower():
            conversation.status = 'completed'
            is_final = True
        elif current_scene_number >= total_scenes - 1:
            conversation.status = 'completed'
            is_final = True
    else:
        conversation.status = 'active'

    # 批量保存所有消息
    db.session.add_all(whole_messages)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '对话推进成功',
        'current_messages': [message.to_dict() for message in whole_messages],
        'current_scene': new_scene,
        'scene_number': current_scene_number + 1,
        'total_scenes': total_scenes,
        'is_final': is_final,
        'status': conversation.status,
        'current_round': conversation.current_round
    })


# 删除对话
@app.route('/api/conversations/<int:conversation_id>', methods=['DELETE'])
@login_required
def delete_conversation(conversation_id):
    """删除对话"""
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=current_user.id).first()

    if not conversation:
        return jsonify({'error': '对话不存在或无权访问'}), 404

    db.session.delete(conversation)
    db.session.commit()

    return jsonify({
        'message': '对话删除成功',
        'conversation_id': conversation_id
    })


# 获取对话详情列表
@app.route('/api/conversations/<int:conversation_id>/messages', methods=['GET'])
@login_required
def get_conversation_messages(conversation_id):
    """获取对话的所有消息"""
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=current_user.id).first()

    if not conversation:
        return jsonify({'error': '对话不存在或无权访问'}), 404

    messages = Message.query.filter_by(conversation_id=conversation_id).order_by('order').all()

    return jsonify([message.to_dict() for message in messages])


# ==================== 获取台词语音生成相关参数 ====================
@app.route('/api/characters/<int:character_id>/upload-reference-audio', methods=['POST'])
@login_required
def upload_reference_audio(character_id):
    """上传角色参考语音"""
    character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()

    if not character:
        return jsonify({'success': False, 'error': '角色不存在或无权访问'}), 404

    if 'audio' not in request.files:
        return jsonify({'success': False, 'error': '没有上传音频文件'}), 400

    file = request.files['audio']
    if file.filename == '':
        return jsonify({'success': False, 'error': '没有选择文件'}), 400

    # 支持的音频格式
    valid_extensions = ['.wav', '.mp3', '.flac', '.ogg', '.m4a', '.aac']
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in valid_extensions:
        return jsonify({
            'success': False,
            'error': f'不支持的音频格式，请上传 {", ".join(valid_extensions)} 格式的文件'
        }), 400

    try:
        # 创建音频目录
        audio_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'audio')
        os.makedirs(audio_dir, exist_ok=True)

        # 以角色名字命名音频文件
        safe_name = "".join(c for c in character.name if c.isalnum() or c in (' ', '-', '_')).strip()
        if not safe_name:
            safe_name = f"character_{character_id}"

        # 如果文件已存在，添加时间戳
        timestamp = int(datetime.now(timezone.utc).timestamp())
        filename = f"{safe_name}_{timestamp}{file_extension}"
        filepath = os.path.join(audio_dir, filename)

        # 保存文件
        file.save(filepath)

        # 更新角色的参考语音路径（相对路径）
        relative_path = f"/uploads/audio/{filename}"
        character.reference_audio = relative_path

        # 如果提供了参考语音文本，也更新
        reference_text = request.form.get('reference_text', '')
        if reference_text:
            character.reference_audio_text = reference_text

        # 如果提供了参考语音语种，也更新
        reference_language = request.form.get('reference_language', '')
        if reference_language:
            character.reference_audio_language = reference_language

        character.updated_at = datetime.now(timezone.utc)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '参考语音上传成功',
            'audio_url': relative_path,
            'filename': filename
        })

    except Exception as e:
        logger.error(f"上传参考语音失败：{e}")
        return jsonify({
            'success': False,
            'error': f'上传参考语音失败：{str(e)}'
        }), 500


@app.route('/uploads/audio/<filename>')
def serve_reference_audio(filename):
    """提供角色参考语音文件访问"""
    return send_from_directory('uploads/audio', filename)


@app.route('/api/voice-languages', methods=['GET'])
@login_required
def get_voice_languages():
    """获取可用的语音输出语种列表"""
    try:
        languages = [
            {'value': '', 'label': '无'},
            {'value': 'zh', 'label': '中文'},
            {'value': 'en', 'label': '英文'},
            {'value': 'ja', 'label': '日语'},
            {'value': 'yue', 'label': '粤语'}
        ]

        return jsonify({
            'success': True,
            'languages': languages
        })

    except Exception as e:
        logger.error(f"获取语种列表失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取语种列表失败：{str(e)}'
        }), 500


# ==================== 翻译 API ====================
@app.route('/api/translate', methods=['POST'])
@login_required
def translate_text():
    """翻译文本，支持角色设定和翻译风格"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': '请求数据不能为空'}), 400

    text = data.get('text', '')
    character_id = data.get('character_id')
    target_language = data.get('target_language', 'en')
    style = data.get('style', 'daily')  # casual/formal/daily

    if not text:
        return jsonify({'success': False, 'error': '翻译文本不能为空'}), 400

    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()
        if not settings or not settings.api_key:
            return jsonify({'success': False, 'error': '请先配置 API 密钥'}), 400

        # 使用缓存的 AgentManager
        agent_manager = get_agent_manager(current_user.id, settings)

        # 获取角色设定
        character_setting = ''
        if character_id:
            character = Character.query.filter_by(id=character_id, user_id=current_user.id).first()
            if character:
                character_setting = character.to_dict()
                # 构建角色设定字符串
                parts = []
                if character.name:
                    parts.append(f"角色名：{character.name}")
                if character.gender:
                    parts.append(f"性别：{character.gender}")
                if character.description:
                    parts.append(f"描述：{character.description}")
                if character.personality_by_dialogue:
                    parts.append(f"性格特点：{character.personality_by_dialogue}")
                if character.role_dialogue:
                    parts.append(f"台词示例：{character.role_dialogue}")
                character_setting = "。".join(parts)

        # 使用 Translator 进行翻译
        translator = Translator(agent_manager)
        translation_result = translator.translate(
            text=text,
            character_setting=character_setting,
            target_language=target_language,
            style=style
        )

        return jsonify({
            'success': True,
            'message': '翻译成功',
            'translation': translation_result
        })

    except Exception as e:
        logger.error(f"翻译失败：{e}")
        return jsonify({
            'success': False,
            'error': f'翻译失败：{str(e)}'
        }), 500


# ==================== 台词语音生成相关 API ====================

@app.route('/api/conversations/<int:conversation_id>/messages/<int:message_id>/generate-voice', methods=['POST'])
@login_required
def generate_message_voice(conversation_id, message_id):
    """
    为消息生成语音
    流程：
    1. 检查角色语音属性是否完整
    2. 检查语音文件是否已存在
    3. 如需翻译，先翻译文本
    4. 调用 inference_cli.py 生成语音
    5. 保存语音文件并更新数据库
    """
    # 获取消息
    message = Message.query.filter_by(
        id=message_id,
        conversation_id=conversation_id
    ).first()

    if not message:
        return jsonify({
            'success': False,
            'error': '消息不存在'
        }), 404

    # 检查是否是角色消息
    if message.role != 'character' or not message.character_id:
        return jsonify({
            'success': False,
            'error': '只有角色消息才能生成语音'
        }), 400

    # 获取角色信息
    character = Character.query.filter_by(
        id=message.character_id,
        user_id=current_user.id
    ).first()

    if not character:
        return jsonify({
            'success': False,
            'error': '角色不存在或无权访问'
        }), 404

    # ========== 1. 检查角色语音属性是否完整 ==========
    missing_fields = []
    required_fields = {
        'gpt_model': character.gpt_model,
        'sovits_model': character.sovits_model,
        'reference_audio': character.reference_audio,
        'reference_audio_text': character.reference_audio_text,
        'reference_audio_language': character.reference_audio_language,
        'voice_language': character.voice_language
    }

    for field, value in required_fields.items():
        if not value:
            missing_fields.append(field)

    if missing_fields:
        return jsonify({
            'success': False,
            'error': '角色语音相关设置不全，请完善以下设置：' + ', '.join(_get_field_chinese_name(f) for f in missing_fields),
            'missing_fields': missing_fields,
            'character': character.to_dict()
        }), 400

    # ========== 2. 检查语音文件是否已存在 ==========
    # 语音文件命名格式：角色名_对话 id_消息 id.wav
    gpt_sovits_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'GPT-SoVITS')
    output_dir = os.path.join(gpt_sovits_dir, 'output', character.name)

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 语音文件路径
    audio_filename = f"{character.name}_{conversation_id}_{message_id}.wav"
    audio_path = os.path.join(output_dir, audio_filename)

    # 如果文件已存在，直接返回
    if os.path.exists(audio_path):
        # 构建相对路径用于存储
        relative_audio_path = f"GPT-SoVITS/output/{character.name}/{audio_filename}"

        # 如果数据库中没有记录，更新数据库
        if message.audio_path != relative_audio_path:
            message.audio_path = relative_audio_path
            db.session.commit()

        return jsonify({
            'success': True,
            'message': '语音文件已存在',
            'audio_path': f"/api/gpt-sovits/audio-files/{character.name}/{audio_filename}",
            'audio_url': f"/api/gpt-sovits/audio-files/{character.name}/{audio_filename}",
            'existing': True
        })

    # ========== 3. 处理翻译（如果需要） ==========
    target_language = character.voice_language
    target_text = message.content

    # 如果目标语言不是中文，需要翻译
    if target_language and target_language != 'zh':
        # 检查是否已有翻译
        if message.translated_text:
            target_text = message.translated_text
        else:
            # 调用翻译 API
            try:
                settings = UserSetting.query.filter_by(user_id=current_user.id).first()
                if not settings or not settings.api_key:
                    return jsonify({
                        'success': False,
                        'error': '请先配置 API 密钥以使用翻译功能'
                    }), 400

                agent_manager = AgentManager({
                    'api': {
                        'api_key': settings.api_key,
                        'base_url': settings.base_url,
                        'model': settings.model_name,
                        'temperature': settings.temperature,
                        'max_tokens': settings.max_tokens
                    }
                })

                from agents import Translator
                translator = Translator(agent_manager)

                # 构建角色设定
                character_setting = character.to_dict()
                setting_parts = []
                if character.name:
                    setting_parts.append(f"角色名：{character.name}")
                if character.gender:
                    setting_parts.append(f"性别：{character.gender}")
                if character.description:
                    setting_parts.append(f"描述：{character.description}")
                if character.personality_by_dialogue:
                    setting_parts.append(f"性格特点：{character.personality_by_dialogue}")
                character_setting_str = "。".join(setting_parts)

                # 翻译
                translation_result = translator.translate(
                    text=message.content,
                    character_setting=character_setting_str,
                    target_language=target_language,
                    style='daily'
                )

                target_text = translation_result.get('translated_text', message.content)

                # 保存翻译到数据库
                message.translated_text = target_text
                db.session.commit()

            except Exception as e:
                logger.error(f"翻译失败：{e}")
                return jsonify({
                    'success': False,
                    'error': f'翻译失败：{str(e)}'
                }), 500

    # ========== 新增：路径处理辅助函数 ==========
    import platform

    def normalize_path(path):
        """根据操作系统规范化路径分隔符"""
        if not path:
            return path

        # 将反斜杠替换为正斜杠（统一处理）
        path = path.replace('\\', '/')

        # 获取当前操作系统
        system = platform.system()

        if system == 'Windows':
            # Windows 系统使用反斜杠
            return path.replace('/', '\\')
        else:
            # Linux/Unix/Mac 系统使用正斜杠
            return path

    def join_paths(base_path, relative_path):
        """智能拼接路径，处理相对路径中的 '..' 和分隔符"""
        if not base_path or not relative_path:
            return base_path or relative_path

        # 将相对路径中的反斜杠替换为正斜杠
        relative_path = relative_path.replace('\\', '/')

        # 分割路径
        base_parts = base_path.split('/')
        relative_parts = relative_path.split('/')

        # 处理相对路径中的 '..'
        result_parts = base_parts.copy()

        for part in relative_parts:
            if part == '..':
                if result_parts:
                    result_parts.pop()
            elif part and part != '.':
                result_parts.append(part)

        # 根据操作系统拼接路径
        joined_path = '/'.join(result_parts)

        # 根据当前操作系统转换为正确的分隔符
        return normalize_path(joined_path)

    # ========== 4. 准备 inference_cli.py 所需的参数 ==========
    # 将参考语音文本写入临时文件
    ref_text_filename = f"ref_text_{message_id}.txt"
    ref_text_path = os.path.join(gpt_sovits_dir, ref_text_filename)

    with open(ref_text_path, 'w', encoding='utf-8') as f:
        f.write(character.reference_audio_text)

    # 将目标文本写入临时文件
    target_text_filename = f"target_text_{message_id}.txt"
    target_text_path = os.path.join(gpt_sovits_dir, target_text_filename)

    with open(target_text_path, 'w', encoding='utf-8') as f:
        f.write(target_text)

    # 获取项目根目录（backend目录）
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    gpt_sovits_base_dir = os.path.join(os.path.dirname(backend_dir), 'GPT-SoVITS')

    # 构建模型和音频的绝对路径
    # 先处理 GPT 模型路径
    if character.gpt_model:
        # 如果存储的路径已经是相对路径，需要正确处理
        if character.gpt_model.startswith('GPT-SoVITS/'):
            # 从 GPT-SoVITS 目录开始的相对路径
            gpt_model_path = os.path.join(os.path.dirname(backend_dir), character.gpt_model)
        elif 'GPT-SoVITS' in character.gpt_model:
            # 如果路径中包含 GPT-SoVITS，尝试提取相对部分
            parts = character.gpt_model.split('GPT-SoVITS')
            if len(parts) > 1:
                relative_part = parts[1].lstrip('/\\')
                gpt_model_path = os.path.join(gpt_sovits_base_dir, relative_part)
            else:
                gpt_model_path = join_paths(backend_dir, character.gpt_model)
        else:
            # 其他情况，使用智能拼接
            gpt_model_path = join_paths(backend_dir, character.gpt_model)
    else:
        gpt_model_path = ''

    # 处理 SoVITS 模型路径
    if character.sovits_model:
        # 如果存储的路径已经是相对路径，需要正确处理
        if character.sovits_model.startswith('GPT-SoVITS/'):
            # 从 GPT-SoVITS 目录开始的相对路径
            sovits_model_path = os.path.join(os.path.dirname(backend_dir), character.sovits_model)
        elif 'GPT-SoVITS' in character.sovits_model:
            # 如果路径中包含 GPT-SoVITS，尝试提取相对部分
            parts = character.sovits_model.split('GPT-SoVITS')
            if len(parts) > 1:
                relative_part = parts[1].lstrip('/\\')
                sovits_model_path = os.path.join(gpt_sovits_base_dir, relative_part)
            else:
                sovits_model_path = join_paths(backend_dir, character.sovits_model)
        else:
            # 其他情况，使用智能拼接
            sovits_model_path = join_paths(backend_dir, character.sovits_model)
    else:
        sovits_model_path = ''

    # 处理参考音频路径
    if character.reference_audio:
        # 如果存储的是相对路径（如 uploads/audio/xxx.wav）
        if character.reference_audio.startswith('uploads/'):
            ref_audio_path = os.path.join(backend_dir, character.reference_audio)
        else:
            # 其他情况，使用智能拼接
            ref_audio_path = join_paths(backend_dir, character.reference_audio)
    else:
        ref_audio_path = ''

    # 规范化所有路径（根据当前操作系统转换分隔符）
    gpt_model_path = normalize_path(gpt_model_path)
    sovits_model_path = normalize_path(sovits_model_path)
    ref_audio_path = normalize_path(ref_audio_path)
    ref_text_path = normalize_path(ref_text_path)
    target_text_path = normalize_path(target_text_path)

    # 验证文件是否存在
    missing_files = []
    if not os.path.exists(gpt_model_path):
        missing_files.append(f'GPT 模型：{gpt_model_path}')
    if not os.path.exists(sovits_model_path):
        missing_files.append(f'SoVITS 模型：{sovits_model_path}')
    if not os.path.exists(ref_audio_path):
        missing_files.append(f'参考音频：{ref_audio_path}')
    if not os.path.exists(ref_text_path):
        missing_files.append(f'参考文本：{ref_text_path}')
    if not os.path.exists(target_text_path):
        missing_files.append(f'目标文本：{target_text_path}')

    # 打印调试信息
    logger.info(f"路径信息：")
    logger.info(f"  backend_dir: {backend_dir}")
    logger.info(f"  gpt_sovits_base_dir: {gpt_sovits_base_dir}")
    logger.info(f"  gpt_model_path: {gpt_model_path}")
    logger.info(f"  sovits_model_path: {sovits_model_path}")
    logger.info(f"  ref_audio_path: {ref_audio_path}")

    if missing_files:
        # 清理临时文件
        try:
            os.remove(ref_text_path)
            os.remove(target_text_path)
        except:
            pass
        return jsonify({
            'success': False,
            'error': '以下文件不存在：' + '; '.join(missing_files)
        }), 400

    # ========== 5. 调用 inference_cli.py 生成语音 ==========
    try:
        # 获取 inference_cli.py 的路径
        inference_cli_path = os.path.join(gpt_sovits_dir, 'GPT_SoVITS', 'inference_cli.py')

        if not os.path.exists(inference_cli_path):
            return jsonify({
                'success': False,
                'error': f'inference_cli.py 不存在：{inference_cli_path}'
            }), 404

        # 语言代码映射
        language_map = {
            'zh': '中文',
            'en': '英文',
            'ja': '日文',
            'yue': '中文'  # 粤语暂时用中文代替
        }

        ref_language = language_map.get(character.reference_audio_language, '中文')
        target_language_name = language_map.get(target_language, '中文')

        # 构建命令
        import subprocess

        # 先激活 conda 环境，然后执行脚本
        # 使用 shell 脚本方式执行
        command = f"""
        source ~/miniconda3/bin/activate gpt && \
        cd {gpt_sovits_dir} && \
        python {inference_cli_path} \
            --gpt_model "{gpt_model_path}" \
            --sovits_model "{sovits_model_path}" \
            --ref_audio "{ref_audio_path}" \
            --ref_text "{ref_text_path}" \
            --ref_language "{ref_language}" \
            --target_text "{target_text_path}" \
            --target_language "{target_language_name}" \
            --output_path "{output_dir}"
        """

        logger.info(f"执行语音生成命令：{command}")

        # 执行命令
        result = subprocess.run(
            command,
            shell=True,
            executable='/bin/bash',
            capture_output=True,
            text=True,
            timeout=120  # 2 分钟超时
        )

        # 清理临时文件
        try:
            os.remove(ref_text_path)
            os.remove(target_text_path)
        except:
            pass

        # 检查执行结果
        if result.returncode != 0:
            logger.error(f"语音生成失败：{result.stderr}")
            return jsonify({
                'success': False,
                'error': f'语音生成失败：{result.stderr}'
            }), 500

        # 检查输出文件是否生成
        output_wav_path = os.path.join(output_dir, 'output.wav')
        if not os.path.exists(output_wav_path):
            return jsonify({
                'success': False,
                'error': '语音文件生成失败，未找到输出文件'
            }), 500

        # 重命名输出文件
        final_audio_path = os.path.join(output_dir, audio_filename)

        # 如果目标文件已存在，先删除
        if os.path.exists(final_audio_path):
            os.remove(final_audio_path)

        # 重命名
        os.rename(output_wav_path, final_audio_path)

        # 更新数据库
        relative_audio_path = f"GPT-SoVITS/output/{character.name}/{audio_filename}"
        message.audio_path = relative_audio_path
        db.session.commit()

        logger.info(f"语音生成成功：{final_audio_path}")

        return jsonify({
            'success': True,
            'message': '语音生成成功',
            'audio_path': f"/api/gpt-sovits/audio-files/{character.name}/{audio_filename}",
            'audio_url': f"/api/gpt-sovits/audio-files/{character.name}/{audio_filename}",
            'translated_text': target_text if target_language != 'zh' else None
        })

    except subprocess.TimeoutExpired:
        # 清理临时文件
        try:
            os.remove(ref_text_path)
            os.remove(target_text_path)
        except:
            pass
        return jsonify({
            'success': False,
            'error': '语音生成超时，请稍后重试'
        }), 500
    except Exception as e:
        # 清理临时文件
        try:
            os.remove(ref_text_path)
            os.remove(target_text_path)
        except:
            pass
        logger.error(f"语音生成异常：{e}")
        return jsonify({
            'success': False,
            'error': f'语音生成异常：{str(e)}'
        }), 500


def _get_field_chinese_name(field):
    """获取字段的中文名称"""
    field_names = {
        'gpt_model': 'GPT 模型',
        'sovits_model': 'SoVITS 模型',
        'reference_audio': '参考音频',
        'reference_audio_text': '参考音频文本',
        'reference_audio_language': '参考音频语言',
        'voice_language': '输出语言'
    }
    return field_names.get(field, field)


# ==================== AI 工具箱路由 ====================
# ========== AI 工具箱-剧本专家 ==========
@app.route('/api/ai-toolbox/script/chat', methods=['POST'])
@login_required
def script_expert_chat():
    """剧本专家对话"""
    data = request.get_json()
    if not data or not data.get('prompt'):
        return jsonify({'success': False, 'error': '请输入消息内容'}), 400

    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()
        if not settings or not settings.api_key:
            return jsonify({'success': False, 'error': '请先配置 API 密钥'}), 400

        # 使用缓存的 AgentManager
        agent_manager = get_agent_manager(current_user.id, settings)

        prompt = data['prompt']
        chat_id = data.get('chat_id')

        if chat_id:
            script_chat = ScriptChat.query.filter_by(id=chat_id, user_id=current_user.id).first()
            if not script_chat:
                return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404
        else:
            script_chat = ScriptChat(
                user_id=current_user.id,
                title=prompt[:50] + '...' if len(prompt) > 50 else prompt
            )
            db.session.add(script_chat)
            db.session.flush()

        last_message = ScriptMessage.query.filter_by(script_chat_id=script_chat.id).order_by(
            ScriptMessage.order.desc()).first()
        user_order = last_message.order + 1 if last_message else 0

        user_message = ScriptMessage(
            script_chat_id=script_chat.id,
            role='user',
            content=prompt,
            message_type='text',
            order=user_order
        )
        db.session.add(user_message)

        system_prompt = """## 剧本专家系统提示

        你是一个专业的剧本创作助手，专门帮助用户进行剧本创作对话。

        ### 核心职责
        1. **创意激发**：根据用户需求提供有创意的剧本构思
        2. **专业指导**：提供专业的剧本创作建议
        3. **问题解答**：回答用户关于剧本创作的问题
        4. **灵感启发**：激发用户的创作灵感

        ### 对话风格
        - 友好、专业、有创意
        - 提供具体的创作建议
        - 鼓励用户分享更多细节
        - 帮助用户完善创作思路"""

        user_message_text = f"用户创作需求：{prompt}请以剧本专家的身份进行回复，提供专业的创作建议和指导。"

        response = agent_manager.client.chat.completions.create(
            model=settings.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message_text}
            ],
            temperature=0.7,
            max_tokens=1000
        )

        ai_response = response.choices[0].message.content

        ai_order = user_order + 1
        ai_message = ScriptMessage(
            script_chat_id=script_chat.id,
            role='assistant',
            content=ai_response,
            message_type='text',
            order=ai_order
        )
        db.session.add(ai_message)

        script_chat.updated_at = datetime.now(timezone.utc)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': ai_response,
            'response': ai_response,
            'chat_id': script_chat.id,
            'chat_title': script_chat.title
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"对话失败：{e}")
        return jsonify({'success': False, 'error': f'对话失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/generate', methods=['POST'])
@login_required
def generate_script_outline():
    """生成剧本大纲"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': '请求数据不能为空'}), 400

    conversation_history = data.get('conversation_history', [])
    user_input = data.get('user_input', '')

    if not conversation_history and not user_input:
        return jsonify({'success': False, 'error': '请输入剧本创作需求'}), 400

    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()
        if not settings or not settings.api_key:
            return jsonify({'success': False, 'error': '请先配置 API 密钥'}), 400

        # 使用缓存的 AgentManager
        agent_manager = get_agent_manager(current_user.id, settings)

        conversation_text = ""
        if conversation_history:
            for message in conversation_history:
                if message.get('role') == 'user':
                    conversation_text += f"用户：{message.get('content', '')}\n"
                elif message.get('role') == 'assistant':
                    conversation_text += f"剧本专家：{message.get('content', '')}\n"
        elif user_input:
            conversation_text = f"用户：{user_input}\n"

        from agents import ScriptGenerator
        script_generator = ScriptGenerator(agent_manager)
        script_outline = script_generator.generate_outline_from_conversation(conversation_text)

        return jsonify({
            'success': True,
            'message': '剧本大纲生成成功',
            'outline': script_outline
        })

    except Exception as e:
        logger.error(f"生成剧本大纲失败：{e}")
        return jsonify({'success': False, 'error': f'生成剧本大纲失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/save', methods=['POST'])
@login_required
def save_script_chat():
    """保存剧本创作对话"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': '请求数据不能为空'}), 400

    try:
        return jsonify({
            'success': True,
            'message': '对话保存成功',
            'chat_id': f"script_{int(datetime.now(timezone.utc).timestamp())}"
        })

    except Exception as e:
        logger.error(f"保存对话失败：{e}")
        return jsonify({'success': False, 'error': f'保存对话失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/chats', methods=['GET'])
@login_required
def get_script_chats():
    """获取剧本创作对话列表"""
    try:
        script_chats = ScriptChat.query.filter_by(user_id=current_user.id).order_by(ScriptChat.updated_at.desc()).all()

        return jsonify({
            'success': True,
            'chats': [chat.to_dict() for chat in script_chats]
        })

    except Exception as e:
        logger.error(f"获取对话列表失败：{e}")
        return jsonify({'success': False, 'error': f'获取对话列表失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/chats/<int:chat_id>', methods=['GET'])
@login_required
def get_script_chat(chat_id):
    """获取特定剧本对话详情"""
    try:
        script_chat = ScriptChat.query.filter_by(id=chat_id, user_id=current_user.id).first()

        if not script_chat:
            return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

        messages = ScriptMessage.query.filter_by(script_chat_id=chat_id).order_by(ScriptMessage.order.asc()).all()

        return jsonify({
            'success': True,
            'chat': script_chat.to_dict(),
            'messages': [message.to_dict() for message in messages]
        })

    except Exception as e:
        logger.error(f"获取对话详情失败：{e}")
        return jsonify({'success': False, 'error': f'获取对话详情失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/chats/<int:chat_id>', methods=['DELETE'])
@login_required
def delete_script_chat(chat_id):
    """删除剧本对话"""
    try:
        script_chat = ScriptChat.query.filter_by(id=chat_id, user_id=current_user.id).first()

        if not script_chat:
            return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

        db.session.delete(script_chat)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '对话删除成功',
            'chat_id': chat_id
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"删除对话失败：{e}")
        return jsonify({'success': False, 'error': f'删除对话失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/script/chats/<int:chat_id>/title', methods=['PUT'])
@login_required
def update_script_chat_title(chat_id):
    """更新剧本对话标题"""
    data = request.get_json()
    if not data or not data.get('title'):
        return jsonify({'success': False, 'error': '标题不能为空'}), 400

    try:
        script_chat = ScriptChat.query.filter_by(id=chat_id, user_id=current_user.id).first()

        if not script_chat:
            return jsonify({'success': False, 'error': '对话不存在或无权访问'}), 404

        script_chat.title = data['title']
        script_chat.updated_at = datetime.now(timezone.utc)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '标题更新成功',
            'chat': script_chat.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"更新标题失败：{e}")
        return jsonify({'success': False, 'error': f'更新标题失败：{str(e)}'}), 500


@app.route('/api/ai-toolbox/test-connection', methods=['GET'])
@login_required
def test_ai_connection():
    """测试 AI 工具箱连接"""
    try:
        settings = UserSetting.query.filter_by(user_id=current_user.id).first()

        if not settings or not settings.api_key:
            return jsonify({
                'success': False,
                'message': '请先配置 API 密钥',
                'components': {
                    'script_expert': 'requires_api_key',
                    'ai_drawing': 'under_development',
                    'ai_voice': 'under_development'
                }
            })

        return jsonify({
            'success': True,
            'message': 'AI 工具箱连接正常',
            'components': {
                'script_expert': 'available',
                'ai_drawing': 'under_development',
                'ai_voice': 'under_development'
            }
        })

    except Exception as e:
        logger.error(f"测试连接失败：{e}")
        return jsonify({'success': False, 'error': f'测试连接失败：{str(e)}'}), 500


# ========== AI 工具箱-AI绘画(SD-WebUI) ==========
SD_WEBUI_URL = "http://localhost:7860"

# 全局变量存储 SD-WebUI 进程
_sd_webui_process = None
_sd_webui_pid = None


@app.route('/api/sd-webui-proxy/<path:subpath>', methods=['GET', 'POST', 'PUT', 'DELETE'])
@login_required
def sd_webui_proxy(subpath):
    """代理请求到 SD-WebUI 服务"""
    try:
        target_url = urljoin(SD_WEBUI_URL, subpath)
        data = request.get_data()
        headers = dict(request.headers)
        headers['Host'] = 'localhost:7860'
        headers.pop('Content-Length', None)
        headers.pop('Content-Type', None)

        if request.method == 'GET':
            resp = requests.get(target_url, headers=headers, params=request.args, stream=True)
        elif request.method == 'POST':
            if request.files:
                files = {}
                for key, file in request.files.items():
                    files[key] = (file.filename, file.stream, file.mimetype)
                resp = requests.post(target_url, files=files, data=request.form, headers=headers, stream=True)
            else:
                content_type = request.headers.get('Content-Type', '')
                if 'application/json' in content_type:
                    resp = requests.post(target_url, json=request.get_json(), headers=headers, stream=True)
                else:
                    resp = requests.post(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'PUT':
            resp = requests.put(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'DELETE':
            resp = requests.delete(target_url, headers=headers, stream=True)
        else:
            return jsonify({'error': f'不支持的请求方法：{request.method}'}), 405

        response_headers = dict(resp.headers)
        response_headers.pop('Content-Encoding', None)
        response_headers.pop('Transfer-Encoding', None)

        return resp.content, resp.status_code, response_headers.items()

    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'error': '无法连接到 SD-WebUI 服务',
            'message': '请确保 SD-WebUI 服务正在运行（端口 7860）'
        }), 503
    except Exception as e:
        logger.error(f"代理请求失败：{e}")
        return jsonify({
            'success': False,
            'error': f'代理请求失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/status', methods=['GET'])
@login_required
def check_sd_webui_status():
    """检查 SD-WebUI 服务状态"""
    try:
        resp = requests.get(f"{SD_WEBUI_URL}/", timeout=5)
        if resp.status_code == 200:
            return jsonify({
                'success': True,
                'status': 'running',
                'message': 'SD-WebUI 服务运行正常'
            })
        else:
            return jsonify({
                'success': False,
                'status': 'unavailable',
                'message': f'SD-WebUI 服务返回状态码：{resp.status_code}'
            })
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'status': 'stopped',
            'message': 'SD-WebUI 服务未运行'
        })
    except Exception as e:
        logger.error(f"检查服务状态失败：{e}")
        return jsonify({
            'success': False,
            'status': 'error',
            'message': f'检查服务状态失败：{str(e)}'
        })


@app.route('/api/sd-webui/start', methods=['POST'])
@login_required
def start_sd_webui():
    """启动 SD-WebUI 服务（使用 miniconda webui 环境）- 前台运行"""
    global _sd_webui_process, _sd_webui_pid

    try:
        # 检查是否已经在运行
        if _sd_webui_process is not None and _sd_webui_process.poll() is None:
            return jsonify({
                'success': True,
                'message': 'SD-WebUI 服务已在运行中',
                'pid': _sd_webui_pid
            })

        # 使用相对路径获取 sd-webui-forge-aki-v1.0 目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        sd_webui_dir = os.path.join(current_dir, '..', 'sd-webui-forge-aki-v1.0')

        logger.info(f"正在启动 SD-WebUI 服务，使用 miniconda webui 环境")
        logger.info(f"工作目录：{sd_webui_dir}")

        # 检查目录是否存在
        if not os.path.exists(sd_webui_dir):
            logger.error(f"SD-WebUI 目录不存在: {sd_webui_dir}")
            return jsonify({
                'success': False,
                'error': f'SD-WebUI 目录不存在: {sd_webui_dir}'
            }), 404

        # 构建要在前台运行的命令
        # 使用 && 连接命令，这样日志会直接输出到当前控制台
        command = f"""
        cd {sd_webui_dir} && \
        source ~/miniconda3/bin/activate webui && \
        python launch.py \
        --listen --port 7860 \
        --skip-torch-cuda-test \
        --disable-ipex-hijack \
        --theme dark \
        --all-in-fp32 \
        --no-half \
        --disable-xformers \
        --api \
        --no-download-sd-model \
        --skip-python-version-check \
        --skip-prepare-environment
        """

        logger.info(f"执行命令: {command}")

        # 使用 Popen 但将输出直接连接到当前进程
        _sd_webui_process = subprocess.Popen(
            command,
            shell=True,
            executable='/bin/bash',
            cwd=sd_webui_dir,
            # 不重定向输出，让日志直接打印到当前控制台
            stdout=None,
            stderr=None
        )
        _sd_webui_pid = _sd_webui_process.pid

        logger.info(f"SD-WebUI 服务已在前台启动，PID: {_sd_webui_pid} (使用 miniconda webui 环境)")
        logger.info("服务日志将直接显示在控制台")

        return jsonify({
            'success': True,
            'message': 'SD-WebUI 服务启动中，请稍候...',
            'pid': _sd_webui_pid,
            'directory': sd_webui_dir,
            'environment': 'miniconda webui',
            'note': '服务启动可能需要几分钟时间，日志将直接显示在服务器控制台'
        })

    except Exception as e:
        logger.error(f"启动 SD-WebUI 服务失败：{e}")
        return jsonify({
            'success': False,
            'error': f'启动 SD-WebUI 服务失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/stop', methods=['POST'])
@login_required
def stop_sd_webui():
    """终止 SD-WebUI 服务（改进版）"""
    global _sd_webui_process, _sd_webui_pid

    try:
        if _sd_webui_process is None:
            # 尝试通过进程名查找并终止
            return jsonify({
                'success': False,
                'error': '没有找到正在运行的 SD-WebUI 进程'
            }), 400

        logger.info(f"正在终止 SD-WebUI 服务，PID: {_sd_webui_pid}")

        # 获取进程对象
        process = _sd_webui_process

        # 方法1：尝试通过 psutil 获取整个进程树并终止
        try:
            parent = psutil.Process(_sd_webui_pid)
            children = parent.children(recursive=True)

            # 先终止子进程
            for child in children:
                try:
                    logger.info(f"终止子进程 PID: {child.pid}")
                    child.terminate()
                except:
                    pass

            # 给子进程一些时间退出
            gone, alive = psutil.wait_procs(children, timeout=5)

            # 如果还有存活的，强制杀掉
            for child in alive:
                try:
                    logger.info(f"强制杀掉子进程 PID: {child.pid}")
                    child.kill()
                except:
                    pass

            # 终止父进程
            logger.info(f"终止父进程 PID: {parent.pid}")
            parent.terminate()

            try:
                parent.wait(timeout=5)
            except psutil.TimeoutExpired:
                logger.warning(f"父进程终止超时，强制杀掉")
                parent.kill()

        except psutil.NoSuchProcess:
            logger.warning(f"进程 {_sd_webui_pid} 不存在")
        except Exception as e:
            logger.error(f"使用 psutil 终止进程失败：{e}")

            # 方法2：回退到使用 subprocess 方法
            if os.name == 'nt':
                # Windows: 使用 taskkill 强制终止进程树
                try:
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(_sd_webui_pid)],
                                   capture_output=True, timeout=5)
                except:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
            else:
                # Linux: 发送 SIGTERM 到整个进程组
                try:
                    pgid = os.getpgid(_sd_webui_pid)
                    os.killpg(pgid, signal.SIGTERM)
                    time.sleep(2)
                    os.killpg(pgid, signal.SIGKILL)
                except:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()

        # 确保进程状态更新
        if process.poll() is None:
            logger.warning(f"进程仍然存活，强制终止")
            try:
                process.kill()
                process.wait(timeout=3)
            except:
                pass

        logger.info(f"SD-WebUI 服务已终止，PID: {_sd_webui_pid}")

        # 清理全局变量
        _sd_webui_process = None
        _sd_webui_pid = None

        return jsonify({
            'success': True,
            'message': 'SD-WebUI 服务已停止'
        })

    except Exception as e:
        logger.error(f"终止 SD-WebUI 服务失败：{e}")
        import traceback
        traceback.print_exc()

        # 出错时也清理变量
        _sd_webui_process = None
        _sd_webui_pid = None

        return jsonify({
            'success': False,
            'error': f'终止 SD-WebUI 服务失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/process-info', methods=['GET'])
@login_required
def get_sd_webui_process_info():
    """获取 SD-WebUI 进程信息"""
    global _sd_webui_process, _sd_webui_pid

    try:
        if _sd_webui_process is not None and _sd_webui_process.poll() is None:
            return jsonify({
                'success': True,
                'running': True,
                'pid': _sd_webui_pid,
                'status': 'running'
            })
        else:
            _sd_webui_process = None
            _sd_webui_pid = None
            return jsonify({
                'success': True,
                'running': False,
                'status': 'stopped'
            })
    except Exception as e:
        logger.error(f"获取进程信息失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取进程信息失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/outputs', methods=['GET'])
@login_required
def get_sd_webui_outputs():
    """获取 SD-WebUI 输出目录的文件列表（支持多级目录）"""
    try:
        # 获取查询参数
        path = request.args.get('path', '')  # 当前路径，相对于输出目录
        max_depth = request.args.get('max_depth', default=3, type=int)  # 最大递归深度
        max_depth = min(max(max_depth, 1), 10)  # 限制在 1-10 之间
        max_files = request.args.get('max_files', default=500, type=int)  # 最大文件数量

        # SD-WebUI 输出目录路径
        sd_webui_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sd-webui-forge-aki-v1.0',
                                    'outputs')

        # 当前要显示的目录
        current_dir = sd_webui_dir
        if path:
            # 安全检查：防止路径遍历攻击
            safe_path = os.path.normpath(path).lstrip(os.sep)
            current_dir = os.path.join(sd_webui_dir, safe_path)

            # 确保路径在输出目录内
            if not current_dir.startswith(sd_webui_dir):
                return jsonify({
                    'success': False,
                    'error': '非法路径访问'
                }), 400

        if not os.path.exists(current_dir):
            return jsonify({
                'success': False,
                'error': '目录不存在',
                'files': [],
                'folders': []
            })

        if not os.path.isdir(current_dir):
            return jsonify({
                'success': False,
                'error': '路径不是目录'
            }), 400

        def scan_directory(dir_path, current_depth=0):
            """递归扫描目录，添加早期退出条件优化性能"""
            if current_depth > max_depth:
                return {'folders': [], 'files': [], 'truncated': True}

            result = {
                'folders': [],
                'files': [],
                'truncated': False
            }

            try:
                items = list(os.listdir(dir_path))

                # 先处理文件夹，再处理文件，确保文件夹优先返回
                folders_first = []
                files_first = []
                for item in items:
                    if os.path.isdir(os.path.join(dir_path, item)):
                        folders_first.append(item)
                    else:
                        files_first.append(item)

                # 合并列表，文件夹在前
                sorted_items = folders_first + files_first

                for item in sorted_items:
                    # 检查是否已达到文件数量限制
                    if len(result['files']) >= max_files:
                        result['truncated'] = True
                        break

                    item_path = os.path.join(dir_path, item)

                    # 跳过隐藏文件和系统文件
                    if item.startswith('.') or item.startswith('_'):
                        continue

                    try:
                        stat_info = os.stat(item_path)

                        # 获取相对路径（用于前端导航）
                        rel_path = os.path.relpath(item_path, sd_webui_dir)

                        item_data = {
                            'name': item,
                            'path': item_path,
                            'relative_path': rel_path,
                            'size': stat_info.st_size if os.path.isfile(item_path) else 0,
                            'size_formatted': format_size(stat_info.st_size) if os.path.isfile(item_path) else '',
                            'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                            'is_folder': os.path.isdir(item_path),
                            'depth': current_depth
                        }

                        if os.path.isdir(item_path):
                            # 递归扫描子目录（但只获取基本信息，不获取文件列表）
                            if current_depth < max_depth:
                                sub_result = scan_directory(item_path, current_depth + 1)
                                item_data['has_subfolders'] = len(sub_result['folders']) > 0
                                item_data['file_count'] = count_files_in_directory(item_path)
                                item_data['image_count'] = count_images_in_directory(item_path)
                            else:
                                item_data['has_subfolders'] = has_subdirectories(item_path)
                                item_data['file_count'] = count_files_in_directory(item_path, depth=1)
                                item_data['image_count'] = count_images_in_directory(item_path, depth=1)
                                item_data['truncated'] = True

                            result['folders'].append(item_data)
                        else:
                            # 只处理图片文件
                            if item.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                                # 生成缩略图和完整图的 URL
                                item_data['thumbnail_url'] = f"/api/sd-webui/outputs/file/{rel_path}?thumbnail=true"
                                item_data['full_url'] = f"/api/sd-webui/outputs/file/{rel_path}"
                                item_data['file_type'] = os.path.splitext(item)[1].lower()
                                result['files'].append(item_data)

                    except (OSError, PermissionError) as e:
                        # 跳过无法访问的文件
                        logger.warning(f"无法访问文件 {item_path}: {e}")
                        continue

            except PermissionError:
                result['error'] = '权限不足，无法访问目录'

            return result

        def format_size(size_bytes):
            """格式化文件大小"""
            if size_bytes == 0:
                return '0 B'

            size_names = ['B', 'KB', 'MB', 'GB', 'TB']
            i = 0
            while size_bytes >= 1024 and i < len(size_names) - 1:
                size_bytes /= 1024.0
                i += 1

            return f"{size_bytes:.2f} {size_names[i]}"

        def count_files_in_directory(dir_path, depth=-1):
            """统计目录中的文件总数（可选择限制深度）"""
            count = 0
            try:
                if depth == 0:
                    return 0

                for item in os.listdir(dir_path):
                    item_path = os.path.join(dir_path, item)
                    if os.path.isfile(item_path):
                        if item.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                            count += 1
                    elif os.path.isdir(item_path) and depth != 0:
                        new_depth = depth - 1 if depth > 0 else depth
                        count += count_files_in_directory(item_path, new_depth)
            except (OSError, PermissionError):
                pass
            return count

        def count_images_in_directory(dir_path, depth=-1):
            """统计目录中的图片数量（可选择限制深度）"""
            return count_files_in_directory(dir_path, depth)  # 复用文件统计函数

        def has_subdirectories(dir_path):
            """检查目录是否有子目录"""
            try:
                for item in os.listdir(dir_path):
                    item_path = os.path.join(dir_path, item)
                    if os.path.isdir(item_path):
                        return True
            except (OSError, PermissionError):
                pass
            return False

        # 获取当前目录的完整路径列表（用于面包屑导航）
        breadcrumbs = []
        if path:
            parts = path.split(os.sep)
            current_breadcrumb_path = ''
            for part in parts:
                if part:
                    current_breadcrumb_path = os.path.join(current_breadcrumb_path,
                                                           part) if current_breadcrumb_path else part
                    breadcrumbs.append({
                        'name': part,
                        'path': current_breadcrumb_path
                    })

        # 扫描当前目录
        scan_result = scan_directory(current_dir)

        # 保存实际文件总数（用于前端分页）
        actual_files_count = len(scan_result['files'])

        # 按修改时间排序
        scan_result['folders'].sort(key=lambda x: x['modified'], reverse=True)
        scan_result['files'].sort(key=lambda x: x['modified'], reverse=True)

        # 添加上级目录信息（如果不是根目录）
        parent_path = None
        if path:
            parent_path = os.path.dirname(path)
            if parent_path == '':
                parent_path = None

        return jsonify({
            'success': True,
            'current_directory': current_dir,
            'current_path': path,
            'parent_path': parent_path,
            'breadcrumbs': breadcrumbs,
            'folders': scan_result['folders'],
            'files': scan_result['files'],
            'total_folders': len(scan_result['folders']),
            'total_files': actual_files_count,  # 实际返回的文件数量
            'has_more_files': scan_result.get('truncated', False) or actual_files_count >= max_files,  # 是否有更多文件
            'max_depth': max_depth,
            'truncated': scan_result.get('truncated', False),
            'error': scan_result.get('error')
        })

    except Exception as e:
        logger.error(f"获取输出文件失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取输出文件失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/outputs/folder/<path:folder_path>', methods=['GET'])
@login_required
def get_sd_webui_folder_contents(folder_path):
    """获取指定文件夹的内容（支持多级路径）"""
    try:
        sd_webui_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sd-webui-forge-aki-v1.0',
                                    'outputs')

        # 规范化路径
        safe_path = os.path.normpath(folder_path).lstrip(os.sep)
        full_path = os.path.join(sd_webui_dir, safe_path)

        # 安全检查：确保路径在输出目录内
        if not full_path.startswith(sd_webui_dir):
            return jsonify({
                'success': False,
                'error': '非法路径'
            }), 400

        if not os.path.exists(full_path):
            return jsonify({
                'success': False,
                'error': '文件夹不存在'
            }), 404

        if not os.path.isdir(full_path):
            return jsonify({
                'success': False,
                'error': '不是文件夹'
            }), 400

        images = []

        for item in os.listdir(full_path):
            item_path = os.path.join(full_path, item)
            if os.path.isfile(item_path) and item.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                try:
                    stat_info = os.stat(item_path)

                    # 获取相对路径（用于URL构建）
                    rel_path = os.path.relpath(item_path, sd_webui_dir)

                    images.append({
                        'name': item,
                        'path': item_path,
                        'relative_path': rel_path,
                        'size': stat_info.st_size,
                        'size_formatted': f"{stat_info.st_size / 1024:.2f} KB" if stat_info.st_size < 1024 * 1024 else f"{stat_info.st_size / 1024 / 1024:.2f} MB",
                        'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                        'thumbnail_url': f"/api/sd-webui/outputs/file/{rel_path}?thumbnail=true",
                        'full_url': f"/api/sd-webui/outputs/file/{rel_path}",
                        'file_type': os.path.splitext(item)[1].lower()
                    })
                except (OSError, PermissionError) as e:
                    logger.warning(f"无法访问文件 {item_path}: {e}")
                    continue

        # 按修改时间排序
        images.sort(key=lambda x: x['modified'], reverse=True)

        # 获取面包屑导航
        breadcrumbs = []
        parts = safe_path.split(os.sep)
        current_breadcrumb_path = ''
        for part in parts:
            if part:
                current_breadcrumb_path = os.path.join(current_breadcrumb_path,
                                                       part) if current_breadcrumb_path else part
                breadcrumbs.append({
                    'name': part,
                    'path': current_breadcrumb_path
                })

        # 获取上级目录路径
        parent_path = os.path.dirname(safe_path) if safe_path else None
        if parent_path == '':
            parent_path = None

        return jsonify({
            'success': True,
            'folder': safe_path,
            'folder_path': full_path,
            'parent_path': parent_path,
            'breadcrumbs': breadcrumbs,
            'images': images,
            'total_images': len(images)
        })

    except Exception as e:
        logger.error(f"获取文件夹内容失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取文件夹内容失败：{str(e)}'
        }), 500


@app.route('/api/sd-webui/outputs/file/<path:file_path>', methods=['GET'])
@login_required
def get_sd_webui_output_file(file_path):
    """获取输出文件（支持图片预览和多级目录）"""
    try:
        sd_webui_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sd-webui-forge-aki-v1.0',
                                    'outputs')

        # 规范化路径并组合
        safe_path = os.path.normpath(file_path).lstrip(os.sep)
        full_path = os.path.join(sd_webui_dir, safe_path)

        # 安全检查：确保路径在输出目录内
        if not full_path.startswith(sd_webui_dir):
            return jsonify({'error': '非法路径'}), 400

        if not os.path.exists(full_path):
            return jsonify({'error': '文件不存在'}), 404

        # 检查是否是图片
        thumbnail = request.args.get('thumbnail', 'false').lower() == 'true'

        if full_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
            if thumbnail:
                # 返回缩略图（使用 PIL 调整大小）
                try:
                    from PIL import Image
                    import io

                    # 打开图片并生成缩略图
                    img = Image.open(full_path)

                    # 转换为 RGB 模式（如果是 RGBA 的话）
                    if img.mode in ('RGBA', 'LA', 'P'):
                        rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                        img = rgb_img

                    # 生成缩略图
                    img.thumbnail((200, 200))

                    # 保存到 BytesIO
                    img_io = io.BytesIO()
                    img.save(img_io, format='JPEG', quality=80, optimize=True)
                    img_io.seek(0)

                    # 返回缩略图
                    return send_file(
                        img_io,
                        mimetype='image/jpeg',
                        as_attachment=False,
                        download_name=f'thumbnail_{os.path.basename(full_path)}.jpg'
                    )

                except ImportError:
                    logger.warning("PIL 库未安装，无法生成缩略图")
                    # 如果没有 PIL，返回原图
                    return send_from_directory(
                        os.path.dirname(full_path),
                        os.path.basename(full_path)
                    )
                except Exception as e:
                    logger.warning(f"生成缩略图失败：{e}")
                    # 如果缩略图生成失败，返回原图
                    return send_from_directory(
                        os.path.dirname(full_path),
                        os.path.basename(full_path)
                    )

            # 返回原图
            return send_from_directory(
                os.path.dirname(full_path),
                os.path.basename(full_path)
            )
        else:
            return jsonify({'error': '不支持的文件类型'}), 400

    except Exception as e:
        logger.error(f"获取文件失败：{e}")
        return jsonify({'error': f'获取文件失败：{str(e)}'}), 500


# ========== 台词生成语音模型相关 API ==========
@app.route('/api/voice-models', methods=['GET'])
@login_required
def get_voice_models():
    """获取可用的 GPT 模型列表"""
    try:
        # GPT-SoVITS GPT 模型目录（使用相对路径）
        model_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'GPT-SoVITS', 'GPT_weights_v2Pro')

        voice_models = []

        # 添加空选项
        voice_models.append({
            'value': '',
            'label': '无'
        })

        # 检查目录是否存在
        if os.path.exists(model_dir):
            # 遍历目录查找 .ckpt 文件
            for filename in os.listdir(model_dir):
                if filename.endswith('.ckpt'):
                    # 使用相对路径存储
                    rel_path = os.path.relpath(os.path.join(model_dir, filename), os.path.dirname(__file__))
                    voice_models.append({
                        'value': rel_path,
                        'label': filename
                    })

        return jsonify({
            'success': True,
            'models': voice_models
        })

    except Exception as e:
        logger.error(f"获取 GPT 模型列表失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取 GPT 模型列表失败：{str(e)}'
        }), 500


@app.route('/api/sovits-models', methods=['GET'])
@login_required
def get_sovits_models():
    """获取可用的 SoVITS 模型列表"""
    try:
        # GPT-SoVITS SoVITS 模型目录（使用相对路径）
        model_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'GPT-SoVITS', 'SoVITS_weights_v2Pro')

        sovits_models = []

        # 添加空选项
        sovits_models.append({
            'value': '',
            'label': '无'
        })

        # 检查目录是否存在
        if os.path.exists(model_dir):
            # 遍历目录查找 .pth 文件
            for filename in os.listdir(model_dir):
                if filename.endswith('.pth'):
                    # 使用相对路径存储
                    rel_path = os.path.relpath(os.path.join(model_dir, filename), os.path.dirname(__file__))
                    sovits_models.append({
                        'value': rel_path,
                        'label': filename
                    })

        return jsonify({
            'success': True,
            'models': sovits_models
        })

    except Exception as e:
        logger.error(f"获取 SoVITS 模型列表失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取 SoVITS 模型列表失败：{str(e)}'
        }), 500


# ========== AI 工具箱-AI绘画(GPT-SoVITS) ==========
GPT_SOVITS_TRAIN_URL = "http://localhost:9874"  # 训练服务端口
GPT_SOVITS_INFERENCE_URL = "http://localhost:9872"  # 推理服务端口

# 全局变量存储 GPT-SoVITS 进程
_gpt_sovits_train_process = None
_gpt_sovits_train_pid = None
_gpt_sovits_inference_process = None
_gpt_sovits_inference_pid = None


@app.route('/api/gpt-sovits/train-status', methods=['GET'])
@login_required
def check_gpt_sovits_train_status():
    """检查 GPT-SoVITS 训练服务状态"""
    try:
        resp = requests.get(f"{GPT_SOVITS_TRAIN_URL}/", timeout=5)
        if resp.status_code == 200:
            return jsonify({
                'success': True,
                'status': 'running',
                'message': 'GPT-SoVITS 训练服务运行正常'
            })
        else:
            return jsonify({
                'success': False,
                'status': 'unavailable',
                'message': f'GPT-SoVITS 训练服务返回状态码：{resp.status_code}'
            })
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'status': 'stopped',
            'message': 'GPT-SoVITS 训练服务未运行'
        })
    except Exception as e:
        logger.error(f"检查训练服务状态失败：{e}")
        return jsonify({
            'success': False,
            'status': 'error',
            'message': f'检查训练服务状态失败：{str(e)}'
        })


@app.route('/api/gpt-sovits/inference-status', methods=['GET'])
@login_required
def check_gpt_sovits_inference_status():
    """检查 GPT-SoVITS 推理服务状态"""
    try:
        resp = requests.get(f"{GPT_SOVITS_INFERENCE_URL}/", timeout=5)
        if resp.status_code == 200:
            return jsonify({
                'success': True,
                'status': 'running',
                'message': 'GPT-SoVITS 推理服务运行正常'
            })
        else:
            return jsonify({
                'success': False,
                'status': 'unavailable',
                'message': f'GPT-SoVITS 推理服务返回状态码：{resp.status_code}'
            })
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'status': 'stopped',
            'message': 'GPT-SoVITS 推理服务未运行'
        })
    except Exception as e:
        logger.error(f"检查推理服务状态失败：{e}")
        return jsonify({
            'success': False,
            'status': 'error',
            'message': f'检查推理服务状态失败：{str(e)}'
        })


# ========== 修正后的 GPT-SoVITS 训练服务启动函数（Linux + conda环境） ==========
@app.route('/api/gpt-sovits/start-train', methods=['POST'])
@login_required
def start_gpt_sovits_train():
    """启动 GPT-SoVITS 训练服务（在 GPTSoVits conda 环境中）- Linux版本"""
    global _gpt_sovits_train_process, _gpt_sovits_train_pid

    try:
        # 检查是否已经在运行
        if _gpt_sovits_train_process is not None and _gpt_sovits_train_process.poll() is None:
            return jsonify({
                'success': True,
                'message': 'GPT-SoVITS 训练服务已在运行中',
                'pid': _gpt_sovits_train_pid
            })

        # 获取当前脚本所在目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # app.py 在 backend/ 下，GPT-SoVITS 在 GPT-SoVITS/
        gpt_sovits_dir = os.path.join(current_dir, '..', 'GPT-SoVITS')

        # 检查目录是否存在
        if not os.path.exists(gpt_sovits_dir):
            logger.error(f"GPT-SoVITS 目录不存在: {gpt_sovits_dir}")
            return jsonify({
                'success': False,
                'error': f'GPT-SoVITS 目录不存在: {gpt_sovits_dir}'
            }), 404

        # 检查 webui.py 是否存在
        webui_py_path = os.path.join(gpt_sovits_dir, 'webui.py')
        if not os.path.exists(webui_py_path):
            logger.error(f"webui.py 不存在: {webui_py_path}")
            return jsonify({
                'success': False,
                'error': f'webui.py 不存在，请确认 GPT-SoVITS 安装正确'
            }), 404

        logger.info(f"正在启动 GPT-SoVITS 训练服务，使用 conda GPTSoVits 环境")
        logger.info(f"工作目录：{gpt_sovits_dir}")

        # 删除日志文件相关的代码 - 不再创建日志文件

        print(f"\n{'=' * 60}")
        print(f"🚀 正在启动 GPT-SoVITS 训练服务...")
        print(f"📁 工作目录: {gpt_sovits_dir}")
        print(f"💻 使用环境: conda GPTSoVits")
        print(f"{'=' * 60}\n")

        # Linux 下使用 conda 环境启动训练服务
        command = f"""
        cd {gpt_sovits_dir} && \
        source ~/miniconda3/bin/activate gpt && \
        python webui.py zh_CN
        """

        logger.info(f"执行命令: {command}")

        # 使用 Popen 启动进程，输出直接显示在控制台
        _gpt_sovits_train_process = subprocess.Popen(
            command,
            shell=True,
            executable='/bin/bash',
            cwd=gpt_sovits_dir,
            stdout=None,  # 直接输出到控制台
            stderr=None  # 直接输出到控制台
        )

        _gpt_sovits_train_pid = _gpt_sovits_train_process.pid

        print(f"✅ GPT-SoVITS 训练服务已启动，PID: {_gpt_sovits_train_pid}")
        print(f"💡 服务日志将直接显示在控制台\n")

        return jsonify({
            'success': True,
            'message': 'GPT-SoVITS 训练服务启动中，请稍候...',
            'pid': _gpt_sovits_train_pid,
            'environment': 'conda GPTSoVits',
            'directory': gpt_sovits_dir,
            'note': '服务启动中，请查看控制台输出'
        })

    except Exception as e:
        print(f"❌ 启动 GPT-SoVITS 训练服务失败：{e}")
        logger.error(f"启动 GPT-SoVITS 训练服务失败：{e}")
        return jsonify({
            'success': False,
            'error': f'启动 GPT-SoVITS 训练服务失败：{str(e)}'
        }), 500


# ========== 修正后的 GPT-SoVITS 推理服务启动函数（Linux + conda环境） ==========
@app.route('/api/gpt-sovits/start-inference', methods=['POST'])
@login_required
def start_gpt_sovits_inference():
    """启动 GPT-SoVITS 推理服务（在 GPTSoVits conda 环境中）- Linux版本"""
    global _gpt_sovits_inference_process, _gpt_sovits_inference_pid

    try:
        # 检查是否已经在运行
        if _gpt_sovits_inference_process is not None and _gpt_sovits_inference_process.poll() is None:
            return jsonify({
                'success': True,
                'message': 'GPT-SoVITS 推理服务已在运行中',
                'pid': _gpt_sovits_inference_pid
            })

        # 获取当前脚本所在目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # app.py 在 backend/ 下，GPT-SoVITS 在 GPT-SoVITS/
        gpt_sovits_dir = os.path.join(current_dir, '..', 'GPT-SoVITS')

        # 检查目录是否存在
        if not os.path.exists(gpt_sovits_dir):
            logger.error(f"GPT-SoVITS 目录不存在: {gpt_sovits_dir}")
            return jsonify({
                'success': False,
                'error': f'GPT-SoVITS 目录不存在: {gpt_sovits_dir}'
            }), 404

        # 检查 inference_webui.py 是否存在
        inference_script = os.path.join('GPT_SoVITS', 'inference_webui.py')
        inference_py_path = os.path.join(gpt_sovits_dir, inference_script)

        if not os.path.exists(inference_py_path):
            logger.error(f"inference_webui.py 不存在: {inference_py_path}")
            return jsonify({
                'success': False,
                'error': f'inference_webui.py 不存在，请确认 GPT-SoVITS 安装正确'
            }), 404

        logger.info(f"正在启动 GPT-SoVITS 推理服务，使用 conda GPTSoVits 环境")
        logger.info(f"工作目录：{gpt_sovits_dir}")

        # 删除日志文件相关的代码 - 不再创建日志文件

        print(f"\n{'=' * 60}")
        print(f"🚀 正在启动 GPT-SoVITS 推理服务...")
        print(f"📁 工作目录: {gpt_sovits_dir}")
        print(f"💻 使用环境: conda GPTSoVits")
        print(f"{'=' * 60}\n")

        # Linux 下使用 conda 环境启动推理服务
        command = f"""
        cd {gpt_sovits_dir} && \
        source ~/miniconda3/bin/activate gpt && \
        python {inference_script}
        """

        logger.info(f"执行命令: {command}")

        # 使用 Popen 启动进程，输出直接显示在控制台
        _gpt_sovits_inference_process = subprocess.Popen(
            command,
            shell=True,
            executable='/bin/bash',
            cwd=gpt_sovits_dir,
            stdout=None,  # 直接输出到控制台
            stderr=None  # 直接输出到控制台
        )

        _gpt_sovits_inference_pid = _gpt_sovits_inference_process.pid

        print(f"✅ GPT-SoVITS 推理服务已启动，PID: {_gpt_sovits_inference_pid}")
        print(f"💡 服务日志将直接显示在控制台\n")

        return jsonify({
            'success': True,
            'message': 'GPT-SoVITS 推理服务启动中，请稍候...',
            'pid': _gpt_sovits_inference_pid,
            'environment': 'conda GPTSoVits',
            'directory': gpt_sovits_dir,
            'note': '服务启动中，请查看控制台输出'
        })

    except Exception as e:
        print(f"❌ 启动 GPT-SoVITS 推理服务失败：{e}")
        logger.error(f"启动 GPT-SoVITS 推理服务失败：{e}")
        return jsonify({
            'success': False,
            'error': f'启动 GPT-SoVITS 推理服务失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/stop-train', methods=['POST'])
@login_required
def stop_gpt_sovits_train():
    """终止 GPT-SoVITS 训练服务（改进版）"""
    global _gpt_sovits_train_process, _gpt_sovits_train_pid

    try:
        if _gpt_sovits_train_process is None:
            return jsonify({
                'success': False,
                'error': '没有找到正在运行的 GPT-SoVITS 训练进程'
            }), 400

        logger.info(f"正在终止 GPT-SoVITS 训练服务，PID: {_gpt_sovits_train_pid}")

        process = _gpt_sovits_train_process

        # 使用 psutil 终止进程树
        try:
            parent = psutil.Process(_gpt_sovits_train_pid)
            children = parent.children(recursive=True)

            # 先终止子进程
            for child in children:
                try:
                    logger.info(f"终止子进程 PID: {child.pid}")
                    child.terminate()
                except:
                    pass

            # 给子进程一些时间退出
            gone, alive = psutil.wait_procs(children, timeout=5)

            # 强制杀掉存活的子进程
            for child in alive:
                try:
                    logger.info(f"强制杀掉子进程 PID: {child.pid}")
                    child.kill()
                except:
                    pass

            # 终止父进程
            logger.info(f"终止父进程 PID: {parent.pid}")
            parent.terminate()

            try:
                parent.wait(timeout=5)
            except psutil.TimeoutExpired:
                logger.warning(f"父进程终止超时，强制杀掉")
                parent.kill()

        except psutil.NoSuchProcess:
            logger.warning(f"进程 {_gpt_sovits_train_pid} 不存在")
        except Exception as e:
            logger.error(f"终止进程失败：{e}")
            # 回退方法
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(_gpt_sovits_train_pid)],
                               capture_output=True)
            else:
                try:
                    pgid = os.getpgid(_gpt_sovits_train_pid)
                    os.killpg(pgid, signal.SIGTERM)
                    time.sleep(2)
                    os.killpg(pgid, signal.SIGKILL)
                except:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()

        # 确保进程已终止
        if process.poll() is None:
            process.kill()
            process.wait(timeout=3)

        logger.info(f"GPT-SoVITS 训练服务已终止，PID: {_gpt_sovits_train_pid}")

        _gpt_sovits_train_process = None
        _gpt_sovits_train_pid = None

        return jsonify({
            'success': True,
            'message': 'GPT-SoVITS 训练服务已停止'
        })

    except Exception as e:
        logger.error(f"终止 GPT-SoVITS 训练服务失败：{e}")
        import traceback
        traceback.print_exc()

        _gpt_sovits_train_process = None
        _gpt_sovits_train_pid = None

        return jsonify({
            'success': False,
            'error': f'终止 GPT-SoVITS 训练服务失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/stop-inference', methods=['POST'])
@login_required
def stop_gpt_sovits_inference():
    """终止 GPT-SoVITS 推理服务（改进版）"""
    global _gpt_sovits_inference_process, _gpt_sovits_inference_pid

    try:
        if _gpt_sovits_inference_process is None:
            return jsonify({
                'success': False,
                'error': '没有找到正在运行的 GPT-SoVITS 推理进程'
            }), 400

        logger.info(f"正在终止 GPT-SoVITS 推理服务，PID: {_gpt_sovits_inference_pid}")

        process = _gpt_sovits_inference_process

        # 使用 psutil 终止进程树
        try:
            parent = psutil.Process(_gpt_sovits_inference_pid)
            children = parent.children(recursive=True)

            # 先终止子进程
            for child in children:
                try:
                    logger.info(f"终止子进程 PID: {child.pid}")
                    child.terminate()
                except:
                    pass

            # 给子进程一些时间退出
            gone, alive = psutil.wait_procs(children, timeout=5)

            # 强制杀掉存活的子进程
            for child in alive:
                try:
                    logger.info(f"强制杀掉子进程 PID: {child.pid}")
                    child.kill()
                except:
                    pass

            # 终止父进程
            logger.info(f"终止父进程 PID: {parent.pid}")
            parent.terminate()

            try:
                parent.wait(timeout=5)
            except psutil.TimeoutExpired:
                logger.warning(f"父进程终止超时，强制杀掉")
                parent.kill()

        except psutil.NoSuchProcess:
            logger.warning(f"进程 {_gpt_sovits_inference_pid} 不存在")
        except Exception as e:
            logger.error(f"终止进程失败：{e}")
            # 回退方法
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(_gpt_sovits_inference_pid)],
                               capture_output=True)
            else:
                try:
                    pgid = os.getpgid(_gpt_sovits_inference_pid)
                    os.killpg(pgid, signal.SIGTERM)
                    time.sleep(2)
                    os.killpg(pgid, signal.SIGKILL)
                except:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()

        # 确保进程已终止
        if process.poll() is None:
            process.kill()
            process.wait(timeout=3)

        logger.info(f"GPT-SoVITS 推理服务已终止，PID: {_gpt_sovits_inference_pid}")

        _gpt_sovits_inference_process = None
        _gpt_sovits_inference_pid = None

        return jsonify({
            'success': True,
            'message': 'GPT-SoVITS 推理服务已停止'
        })

    except Exception as e:
        logger.error(f"终止 GPT-SoVITS 推理服务失败：{e}")
        import traceback
        traceback.print_exc()

        _gpt_sovits_inference_process = None
        _gpt_sovits_inference_pid = None

        return jsonify({
            'success': False,
            'error': f'终止 GPT-SoVITS 推理服务失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/train-process-info', methods=['GET'])
@login_required
def get_gpt_sovits_train_process_info():
    """获取 GPT-SoVITS 训练进程信息"""
    global _gpt_sovits_train_process, _gpt_sovits_train_pid

    try:
        if _gpt_sovits_train_process is not None and _gpt_sovits_train_process.poll() is None:
            return jsonify({
                'success': True,
                'running': True,
                'pid': _gpt_sovits_train_pid,
                'status': 'running'
            })
        else:
            _gpt_sovits_train_process = None
            _gpt_sovits_train_pid = None
            return jsonify({
                'success': True,
                'running': False,
                'status': 'stopped'
            })
    except Exception as e:
        logger.error(f"获取训练进程信息失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取训练进程信息失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/inference-process-info', methods=['GET'])
@login_required
def get_gpt_sovits_inference_process_info():
    """获取 GPT-SoVITS 推理进程信息"""
    global _gpt_sovits_inference_process, _gpt_sovits_inference_pid

    try:
        if _gpt_sovits_inference_process is not None and _gpt_sovits_inference_process.poll() is None:
            return jsonify({
                'success': True,
                'running': True,
                'pid': _gpt_sovits_inference_pid,
                'status': 'running'
            })
        else:
            _gpt_sovits_inference_process = None
            _gpt_sovits_inference_pid = None
            return jsonify({
                'success': True,
                'running': False,
                'status': 'stopped'
            })
    except Exception as e:
        logger.error(f"获取推理进程信息失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取推理进程信息失败：{str(e)}'
        }), 500


# ========== GPT-SoVITS 代理路由 ==========
@app.route('/api/gpt-sovits/train-proxy/<path:subpath>', methods=['GET', 'POST', 'PUT', 'DELETE'])
@login_required
def gpt_sovits_train_proxy(subpath):
    """代理请求到 GPT-SoVITS 训练服务"""
    try:
        target_url = urljoin(GPT_SOVITS_TRAIN_URL, subpath)
        data = request.get_data()
        headers = dict(request.headers)
        headers['Host'] = 'localhost:9874'
        headers.pop('Content-Length', None)
        headers.pop('Content-Type', None)

        if request.method == 'GET':
            resp = requests.get(target_url, headers=headers, params=request.args, stream=True)
        elif request.method == 'POST':
            if request.files:
                files = {}
                for key, file in request.files.items():
                    files[key] = (file.filename, file.stream, file.mimetype)
                resp = requests.post(target_url, files=files, data=request.form, headers=headers, stream=True)
            else:
                content_type = request.headers.get('Content-Type', '')
                if 'application/json' in content_type:
                    resp = requests.post(target_url, json=request.get_json(), headers=headers, stream=True)
                else:
                    resp = requests.post(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'PUT':
            resp = requests.put(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'DELETE':
            resp = requests.delete(target_url, headers=headers, stream=True)
        else:
            return jsonify({'error': f'不支持的请求方法：{request.method}'}), 405

        response_headers = dict(resp.headers)
        response_headers.pop('Content-Encoding', None)
        response_headers.pop('Transfer-Encoding', None)

        return resp.content, resp.status_code, response_headers.items()

    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'error': '无法连接到 GPT-SoVITS 训练服务',
            'message': '请确保 GPT-SoVITS 训练服务正在运行（端口 9874）'
        }), 503
    except Exception as e:
        logger.error(f"训练代理请求失败：{e}")
        return jsonify({
            'success': False,
            'error': f'训练代理请求失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/inference-proxy/<path:subpath>', methods=['GET', 'POST', 'PUT', 'DELETE'])
@login_required
def gpt_sovits_inference_proxy(subpath):
    """代理请求到 GPT-SoVITS 推理服务"""
    try:
        target_url = urljoin(GPT_SOVITS_INFERENCE_URL, subpath)
        data = request.get_data()
        headers = dict(request.headers)
        headers['Host'] = 'localhost:9872'
        headers.pop('Content-Length', None)
        headers.pop('Content-Type', None)

        if request.method == 'GET':
            resp = requests.get(target_url, headers=headers, params=request.args, stream=True)
        elif request.method == 'POST':
            if request.files:
                files = {}
                for key, file in request.files.items():
                    files[key] = (file.filename, file.stream, file.mimetype)
                resp = requests.post(target_url, files=files, data=request.form, headers=headers, stream=True)
            else:
                content_type = request.headers.get('Content-Type', '')
                if 'application/json' in content_type:
                    resp = requests.post(target_url, json=request.get_json(), headers=headers, stream=True)
                else:
                    resp = requests.post(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'PUT':
            resp = requests.put(target_url, data=data, headers=headers, stream=True)
        elif request.method == 'DELETE':
            resp = requests.delete(target_url, headers=headers, stream=True)
        else:
            return jsonify({'error': f'不支持的请求方法：{request.method}'}), 405

        response_headers = dict(resp.headers)
        response_headers.pop('Content-Encoding', None)
        response_headers.pop('Transfer-Encoding', None)

        return resp.content, resp.status_code, response_headers.items()

    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'error': '无法连接到 GPT-SoVITS 推理服务',
            'message': '请确保 GPT-SoVITS 推理服务正在运行（端口 9872）'
        }), 503
    except Exception as e:
        logger.error(f"推理代理请求失败：{e}")
        return jsonify({
            'success': False,
            'error': f'推理代理请求失败：{str(e)}'
        }), 500


# ========== GPT-SoVITS 音频文件管理 ==========
@app.route('/api/gpt-sovits/audio-files', methods=['GET'])
@login_required
def get_gpt_sovits_audio_files():
    """获取 GPT-SoVITS 生成的音频文件列表（支持多级目录）"""
    try:
        # GPT-SoVITS 输出目录
        gpt_sovits_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'GPT-SoVITS')
        output_dir = os.path.join(gpt_sovits_dir, 'output')

        # 支持通过参数指定文件夹
        folder = request.args.get('folder', '')

        # 当前要显示的目录
        current_dir = output_dir
        if folder:
            safe_folder = os.path.normpath(folder).lstrip(os.sep)
            current_dir = os.path.join(output_dir, safe_folder)

            # 安全检查：确保路径在输出目录内
            if not current_dir.startswith(output_dir):
                return jsonify({
                    'success': False,
                    'error': '非法路径访问',
                    'files': [],
                    'folders': []
                })

        if not os.path.exists(current_dir):
            return jsonify({
                'success': False,
                'error': '目录不存在',
                'files': [],
                'folders': []
            })

        if not os.path.isdir(current_dir):
            return jsonify({
                'success': False,
                'error': '路径不是目录',
                'files': [],
                'folders': []
            })

        folders = []
        files = []

        # 遍历目录
        for item in os.listdir(current_dir):
            item_path = os.path.join(current_dir, item)

            if os.path.isdir(item_path):
                stat_info = os.stat(item_path)
                # 获取相对路径
                rel_path = os.path.relpath(item_path, output_dir)
                folders.append({
                    'name': item,
                    'path': item_path,
                    'relative_path': rel_path,
                    'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat()
                })
            elif item.lower().endswith(('.wav', '.mp3', '.flac', '.ogg')):
                stat_info = os.stat(item_path)
                # 获取相对路径
                rel_path = os.path.relpath(item_path, output_dir)
                files.append({
                    'name': item,
                    'path': item_path,
                    'relative_path': rel_path,
                    'size': stat_info.st_size,
                    'size_formatted': f"{stat_info.st_size / 1024 / 1024:.2f} MB",
                    'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                    'full_url': f"/api/gpt-sovits/audio-files/{rel_path}"
                })

        # 按修改时间排序
        folders.sort(key=lambda x: x['modified'], reverse=True)
        files.sort(key=lambda x: x['modified'], reverse=True)

        # 生成面包屑导航
        breadcrumbs = []
        if folder:
            parts = folder.split(os.sep)
            current_breadcrumb_path = ''
            for part in parts:
                if part:
                    current_breadcrumb_path = os.path.join(current_breadcrumb_path, part) if current_breadcrumb_path else part
                    breadcrumbs.append({
                        'name': part,
                        'path': current_breadcrumb_path
                    })

        # 获取上级目录路径
        parent_path = None
        if folder:
            parent_path = os.path.dirname(folder)
            if parent_path == '':
                parent_path = None

        return jsonify({
            'success': True,
            'current_path': folder,
            'parent_path': parent_path,
            'breadcrumbs': breadcrumbs,
            'folders': folders,
            'files': files,
            'total_folders': len(folders),
            'total_files': len(files)
        })

    except Exception as e:
        logger.error(f"获取音频文件失败：{e}")
        return jsonify({
            'success': False,
            'error': f'获取音频文件失败：{str(e)}'
        }), 500


@app.route('/api/gpt-sovits/audio-files/<path:file_path>', methods=['GET'])
@login_required
def get_gpt_sovits_audio_file(file_path):
    """获取音频文件"""
    try:
        gpt_sovits_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'GPT-SoVITS')
        output_dir = os.path.join(gpt_sovits_dir, 'output')
        full_path = os.path.join(output_dir, file_path)

        # 安全检查
        if not full_path.startswith(output_dir):
            return jsonify({'error': '非法路径'}), 400

        if not os.path.exists(full_path):
            return jsonify({'error': '文件不存在'}), 404

        if full_path.lower().endswith(('.wav', '.mp3', '.flac', '.ogg')):
            return send_from_directory(
                os.path.dirname(full_path),
                os.path.basename(full_path)
            )
        else:
            return jsonify({'error': '不支持的文件类型'}), 400

    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
        # 客户端提前断开连接（如拖动进度条、暂停播放），属于正常现象
        logger.debug("客户端提前断开音频连接（正常行为）")
        return '', 204
    except Exception as e:
        logger.error(f"获取音频文件失败：{e}")
        return jsonify({'error': f'获取音频文件失败：{str(e)}'}), 500


# ========== SocketIO 初始化 ==========
socketio = init_socketio(app)

# ========== 应用启动 ==========
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    # 设置 eventlet 日志级别，减少连接断开的噪音
    logging.getLogger('eventlet').setLevel(logging.WARNING)

    socketio.run(
        app,
        debug=True,
        port=5000,
        allow_unsafe_werkzeug=True
    )
