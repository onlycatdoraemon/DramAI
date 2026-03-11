from flask_socketio import SocketIO, emit, join_room, leave_room

socketio = SocketIO(cors_allowed_origins="*")


def init_socketio(app):
    socketio.init_app(app)

    @socketio.on('connect')
    def handle_connect():
        print('Client connected')
        emit('connected', {'message': 'Connected to server'})

    @socketio.on('disconnect')
    def handle_disconnect():
        print('Client disconnected')

    @socketio.on('join_conversation')
    def handle_join_conversation(data):
        conversation_id = data.get('conversation_id')
        join_room(f'conversation_{conversation_id}')
        emit('joined', {'conversation_id': conversation_id})

    @socketio.on('leave_conversation')
    def handle_leave_conversation(data):
        conversation_id = data.get('conversation_id')
        leave_room(f'conversation_{conversation_id}')
        emit('left', {'conversation_id': conversation_id})

    @socketio.on('new_message')
    def handle_new_message(data):
        conversation_id = data.get('conversation_id')
        message = data.get('message')
        emit('message_received', message, room=f'conversation_{conversation_id}')

    return socketio