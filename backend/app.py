import hashlib
import hmac
import io
import os
import secrets
import uuid
from contextlib import closing
from datetime import datetime
from pathlib import Path
from threading import Lock

import click
from flask import Flask, abort, render_template, request, redirect, url_for, session, jsonify, send_file, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.security import check_password_hash, generate_password_hash

if __package__:
    from .database import DATABASE_URL, connect_db
else:
    from database import DATABASE_URL, connect_db

HOSTED = os.environ.get('VERCEL') == '1'
SECRET_KEY = os.environ.get('DRAGON_CHAT_SECRET_KEY')
if HOSTED and (not DATABASE_URL or len(SECRET_KEY or '') < 32):
    raise RuntimeError('Vercel requires DATABASE_URL (or POSTGRES_URL) and a random DRAGON_CHAT_SECRET_KEY of at least 32 characters.')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HOSTED_FILE_LIMIT = 4 * 1024 * 1024
app = Flask(__name__, template_folder='../templates', static_folder='../public/static')
app.config.update(
    SECRET_KEY=SECRET_KEY or secrets.token_urlsafe(32),
    UPLOAD_FOLDER=PROJECT_ROOT / 'uploads',
    MAX_CONTENT_LENGTH=HOSTED_FILE_LIMIT + 32 * 1024 if HOSTED else 50 * 1024 * 1024,
    SESSION_COOKIE_SECURE=HOSTED,
    SESSION_COOKIE_SAMESITE='Lax',
)

IMAGE_TYPES = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'gif': 'image/gif', 'webp': 'image/webp'}
VIDEO_TYPES = {'mp4': 'video/mp4', 'webm': 'video/webm', 'mov': 'video/quicktime'}

socketio = SocketIO()
if not HOSTED:
    socketio.init_app(app)
    app.config['UPLOAD_FOLDER'].mkdir(exist_ok=True)

schema_lock = Lock()
schema_ready = False


def init_db():
    with closing(connect_db()) as conn, conn:
        if DATABASE_URL:
            conn.execute('SELECT pg_advisory_xact_lock(63204)')
        conn.execute("""CREATE TABLE IF NOT EXISTS users
                        (id TEXT PRIMARY KEY, username TEXT UNIQUE, password TEXT, nickname TEXT,
                         status TEXT DEFAULT 'pending', created_at TEXT, chat_enabled INTEGER DEFAULT 1,
                         upload_enabled INTEGER DEFAULT 1, avatar TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS messages
                        (id TEXT PRIMARY KEY, sender_id TEXT, receiver_id TEXT, content TEXT,
                         timestamp TEXT, file_type TEXT, file_url TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS admins
                        (id TEXT PRIMARY KEY, username TEXT UNIQUE, password TEXT, created_at TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS friend_requests
                        (id TEXT PRIMARY KEY, sender_id TEXT, receiver_id TEXT, status TEXT DEFAULT 'pending', created_at TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS friendships
                        (id TEXT PRIMARY KEY, user1_id TEXT, user2_id TEXT, created_at TEXT)""")
        conn.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')
        if not DATABASE_URL:
            migrate_local_columns(conn)
        conn.execute("""CREATE TABLE IF NOT EXISTS media
                        (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, category TEXT NOT NULL,
                         content_type TEXT NOT NULL, data BYTEA NOT NULL)""")
        conn.execute('CREATE INDEX IF NOT EXISTS messages_conversation_idx ON messages(sender_id, receiver_id, timestamp)')
        conn.execute('CREATE INDEX IF NOT EXISTS messages_media_idx ON messages(file_url)')
        admin_password = os.environ.get('DRAGON_CHAT_ADMIN_PASSWORD')
        if admin_password and len(admin_password) >= 12 and not conn.execute(
            'SELECT id FROM admins WHERE username = ?', ('admin',),
        ).fetchone():
            conn.execute("""INSERT INTO admins (id, username, password, created_at) VALUES (?, ?, ?, ?)
                            ON CONFLICT(username) DO NOTHING""",
                         (str(uuid.uuid4()), 'admin', generate_password_hash(admin_password), datetime.now().isoformat()))


def migrate_local_columns(conn):
    columns = {
        'users': {
            'status': "TEXT DEFAULT 'pending'",
            'created_at': 'TEXT',
            'chat_enabled': 'INTEGER DEFAULT 1',
            'upload_enabled': 'INTEGER DEFAULT 1',
            'avatar': 'TEXT',
        },
        'messages': {'file_type': 'TEXT', 'file_url': 'TEXT'},
    }
    for table, definitions in columns.items():
        existing = {row[1] for row in conn.execute(f'PRAGMA table_info({table})')}
        for name, definition in definitions.items():
            if name not in existing:
                conn.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')


@app.before_request
def prepare_database():
    global schema_ready
    if HOSTED and not schema_ready:
        with schema_lock:
            if not schema_ready:
                init_db()
                schema_ready = True


@app.errorhandler(413)
def upload_too_large(_error):
    limit = '4 MiB' if HOSTED else '50 MiB'
    return jsonify({'error': f'上传文件不能超过 {limit}。'}), 413


@app.cli.command('set-admin-password')
@click.password_option()
def set_admin_password(password):
    """Create the local admin account or reset its password."""
    if len(password) < 12:
        raise click.BadParameter('管理员密码至少需要 12 个字符。', param_hint='password')

    init_db()
    with closing(connect_db()) as conn, conn:
        conn.execute(
            '''INSERT INTO admins (id, username, password, created_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(username) DO UPDATE SET password = excluded.password''',
            (str(uuid.uuid4()), 'admin', generate_password_hash(password), datetime.now().isoformat()),
        )
    click.echo('管理员密码已设置。')


def uses_legacy_password_hash(stored_hash):
    return len(stored_hash) == 64 and all(char in '0123456789abcdef' for char in stored_hash)


def verify_password(stored_hash, password):
    if not stored_hash or not isinstance(password, str):
        return False
    if uses_legacy_password_hash(stored_hash):
        return hmac.compare_digest(stored_hash, hashlib.sha256(password.encode()).hexdigest())
    return check_password_hash(stored_hash, password)


def verify_login(account, password, *, is_admin=False):
    if not account or not verify_password(account['password'], password):
        return False

    if uses_legacy_password_hash(account['password']):
        table = 'admins' if is_admin else 'users'
        with closing(connect_db()) as conn, conn:
            updated = conn.execute(
                f'UPDATE {table} SET password = ? WHERE id = ? AND password = ?',
                (generate_password_hash(password), account['id'], account['password']),
            )
            return updated.rowcount == 1
    return True

def get_user(username):
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()
    if user:
        return {
            'id': user[0], 
            'username': user[1], 
            'password': user[2], 
            'nickname': user[3],
            'status': user[4] if len(user) > 4 else 'pending',
            'created_at': user[5] if len(user) > 5 else None,
            'chat_enabled': user[6] if len(user) > 6 else 1,
            'upload_enabled': user[7] if len(user) > 7 else 1,
            'avatar': user[8] if len(user) > 8 else None
        }
    return None

def get_user_by_id(user_id):
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = c.fetchone()
    conn.close()
    if user:
        return {
            'id': user[0], 
            'username': user[1], 
            'nickname': user[3],
            'status': user[4] if len(user) > 4 else 'pending',
            'created_at': user[5] if len(user) > 5 else None,
            'chat_enabled': user[6] if len(user) > 6 else 1,
            'upload_enabled': user[7] if len(user) > 7 else 1,
            'avatar': user[8] if len(user) > 8 else None
        }
    return None

def save_message(sender_id, receiver_id, content, file_type=None, file_url=None):
    conn = connect_db()
    c = conn.cursor()
    msg_id = str(uuid.uuid4())
    timestamp = datetime.now().isoformat()
    c.execute('INSERT INTO messages (id, sender_id, receiver_id, content, file_type, file_url, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)',
              (msg_id, sender_id, receiver_id, content, file_type, file_url, timestamp))
    conn.commit()
    conn.close()
    return msg_id, timestamp

def get_messages(user1_id, user2_id):
    with closing(connect_db()) as conn:
        rows = conn.execute("""SELECT m.id, m.sender_id, m.receiver_id, m.content, m.timestamp, m.file_type, m.file_url,
                                      sender.avatar, sender.nickname, receiver.avatar, receiver.nickname
                               FROM messages m
                               LEFT JOIN users sender ON sender.id = m.sender_id
                               LEFT JOIN users receiver ON receiver.id = m.receiver_id
                               WHERE (m.sender_id = ? AND m.receiver_id = ?) OR (m.sender_id = ? AND m.receiver_id = ?)
                               ORDER BY m.timestamp, m.id""", (user1_id, user2_id, user2_id, user1_id)).fetchall()
    keys = ('id', 'sender_id', 'receiver_id', 'content', 'timestamp', 'file_type', 'file_url',
            'sender_avatar', 'sender_nickname', 'receiver_avatar', 'receiver_nickname')
    return [dict(zip(keys, row)) for row in rows]

def get_all_users():
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT id, username, nickname, avatar FROM users')
    users = []
    for row in c.fetchall():
        users.append({
            'id': row[0], 
            'username': row[1], 
            'nickname': row[2],
            'avatar': row[3] if len(row) > 3 else None
        })
    conn.close()
    return users

def get_friends(user_id):
    conn = connect_db()
    c = conn.cursor()
    c.execute('''SELECT u.id, u.username, u.nickname, u.avatar FROM friendships f
                 JOIN users u ON (f.user1_id = u.id OR f.user2_id = u.id)
                 WHERE (f.user1_id = ? OR f.user2_id = ?) AND u.id != ?''', 
              (user_id, user_id, user_id))
    friends = []
    for row in c.fetchall():
        friends.append({
            'id': row[0],
            'username': row[1],
            'nickname': row[2],
            'avatar': row[3] if len(row) > 3 else None
        })
    conn.close()
    return friends

def get_friend_requests(user_id):
    conn = connect_db()
    c = conn.cursor()
    c.execute('''SELECT fr.id, fr.sender_id, u.username, u.nickname, u.avatar, fr.created_at 
                 FROM friend_requests fr
                 JOIN users u ON fr.sender_id = u.id
                 WHERE fr.receiver_id = ? AND fr.status = 'pending'
                 ORDER BY fr.created_at DESC''', (user_id,))
    requests = []
    for row in c.fetchall():
        requests.append({
            'id': row[0],
            'sender_id': row[1],
            'sender_username': row[2],
            'sender_nickname': row[3],
            'sender_avatar': row[4] if len(row) > 4 else None,
            'created_at': row[5]
        })
    conn.close()
    return requests

def is_friend(user1_id, user2_id):
    conn = connect_db()
    c = conn.cursor()
    c.execute('''SELECT * FROM friendships 
                 WHERE (user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?)''',
              (user1_id, user2_id, user2_id, user1_id))
    result = c.fetchone()
    conn.close()
    return result is not None

def has_pending_request(sender_id, receiver_id):
    conn = connect_db()
    c = conn.cursor()
    c.execute('''SELECT * FROM friend_requests 
                 WHERE sender_id = ? AND receiver_id = ? AND status = 'pending' ''',
              (sender_id, receiver_id))
    result = c.fetchone()
    conn.close()
    return result is not None

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = get_user_by_id(session['user_id'])
    if not user:
        return redirect(url_for('login'))
    return render_template('chat.html', user=user, hosted=HOSTED, upload_limit=HOSTED_FILE_LIMIT if HOSTED else 0)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = get_user(username)
        if verify_login(user, password):
            session['user_id'] = user['id']
            return redirect(url_for('index'))
        return render_template('login.html', error='用户名或密码错误')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        nickname = request.form.get('nickname', '').strip()
        if not (1 <= len(username) <= 80 and 1 <= len(nickname) <= 80 and 6 <= len(password) <= 256):
            return render_template('register.html', error='请填写有效的用户名、昵称和至少 6 个字符的密码'), 400
        user_id = str(uuid.uuid4())
        with closing(connect_db()) as conn, conn:
            created = conn.execute(
                """INSERT INTO users (id, username, password, nickname, created_at)
                   VALUES (?, ?, ?, ?, ?) ON CONFLICT(username) DO NOTHING""",
                (user_id, username, generate_password_hash(password), nickname, datetime.now().isoformat()),
            )
            if created.rowcount != 1:
                return render_template('register.html', error='用户名已存在'), 409
        session['user_id'] = user_id
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

def store_media(file, allowed_types, *, avatar=False):
    extension = Path(file.filename).suffix.lower().lstrip('.')
    mime_type = allowed_types.get(extension)
    if not mime_type:
        abort(400, description='不支持此文件格式')
    category = 'avatar' if avatar else mime_type.split('/')[0]
    name = f"{uuid.uuid4().hex}.{extension}"
    if HOSTED:
        data = file.stream.read(HOSTED_FILE_LIMIT + 1)
        if len(data) > HOSTED_FILE_LIMIT:
            abort(413)
        if not data:
            abort(400, description='文件为空')
        with closing(connect_db()) as conn, conn:
            conn.execute('INSERT INTO media (id, owner_id, category, content_type, data) VALUES (?, ?, ?, ?, ?)',
                         (name, session['user_id'], category, mime_type, data))
    else:
        file.save(app.config['UPLOAD_FOLDER'] / name)
    return name, category


@app.route('/api/upload', methods=['POST'])
def upload_file():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': '请先登录'}), 401
    user = get_user_by_id(user_id)
    if not user or not user['upload_enabled']:
        return jsonify({'error': '当前账号无法上传文件'}), 403
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'error': '请选择文件'}), 400
    if Path(file.filename).suffix.lower().lstrip('.') not in IMAGE_TYPES.keys() | VIDEO_TYPES.keys():
        return jsonify({'error': '不支持此文件格式'}), 400
    name, category = store_media(file, IMAGE_TYPES | VIDEO_TYPES)
    return jsonify({'url': url_for('uploaded_file', filename=name), 'type': category, 'filename': name})


@app.route('/api/avatar', methods=['POST'])
def upload_avatar():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': '请先登录'}), 401
    user = get_user_by_id(user_id)
    if not user or not user['upload_enabled']:
        return jsonify({'error': '当前账号无法上传头像'}), 403
    file = request.files.get('avatar')
    if not file or not file.filename or Path(file.filename).suffix.lower().lstrip('.') not in IMAGE_TYPES:
        return jsonify({'error': '请选择支持的图片格式'}), 400
    name, _ = store_media(file, IMAGE_TYPES, avatar=True)
    avatar_url = url_for('uploaded_file', filename=name)
    with closing(connect_db()) as conn, conn:
        conn.execute('UPDATE users SET avatar = ? WHERE id = ?', (avatar_url, user_id))
    return jsonify({'url': avatar_url})

@app.route('/api/avatar', methods=['GET'])
def get_avatar():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    user = get_user_by_id(session['user_id'])
    if user and user.get('avatar'):
        return jsonify({'url': user['avatar']})
    
    return jsonify({'url': None})

@app.route('/api/users/<user_id>/avatar', methods=['GET'])
def get_user_avatar(user_id):
    user = get_user_by_id(user_id)
    if user and user.get('avatar'):
        return jsonify({'url': user['avatar']})
    return jsonify({'url': None})

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    if not HOSTED:
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    user_id = session.get('user_id')
    if not user_id and not session.get('admin_id'):
        abort(404)
    with closing(connect_db()) as conn:
        media = conn.execute("""SELECT content_type, data FROM media
                               WHERE id = ? AND (category = 'avatar' OR owner_id = ? OR ? = 1 OR EXISTS (
                                   SELECT 1 FROM messages WHERE file_url = ? AND receiver_id = ?
                               ))""", (filename, user_id, int(bool(session.get('admin_id'))), request.path, user_id)).fetchone()
    if not media:
        abort(404)
    response = send_file(io.BytesIO(bytes(media[1])), mimetype=media[0], download_name=filename, conditional=True)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response

@app.route('/api/users')
def api_users():
    if 'user_id' not in session:
        return jsonify([])
    users = get_all_users()
    current_user_id = session['user_id']
    users = [u for u in users if u['id'] != current_user_id]
    return jsonify(users)

@app.route('/api/user/nickname', methods=['PUT'])
def update_nickname():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    new_nickname = data.get('nickname')
    
    if not new_nickname or len(new_nickname.strip()) == 0:
        return jsonify({'error': '昵称不能为空'}), 400
    
    conn = connect_db()
    c = conn.cursor()
    c.execute('UPDATE users SET nickname = ? WHERE id = ?', (new_nickname.strip(), session['user_id']))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'nickname': new_nickname.strip()})

@socketio.on('join')
def handle_join():
    if 'user_id' in session:
        user_id = session['user_id']
        join_room(user_id)
        print(f'User {user_id} joined room')

@socketio.on('leave')
def handle_leave():
    if 'user_id' in session:
        leave_room(session['user_id'])

def create_message(data):
    sender_id = session.get('user_id')
    if not sender_id:
        return {'error': '请先登录'}, 401
    sender = get_user_by_id(sender_id)
    if not sender or not sender['chat_enabled']:
        return {'error': '当前账号无法发送消息'}, 403
    receiver_id = data.get('receiver_id')
    if not isinstance(receiver_id, str) or not is_friend(sender_id, receiver_id):
        return {'error': '只能向好友发送消息'}, 403
    content = data.get('content') or ''
    if not isinstance(content, str) or len(content) > 4000:
        return {'error': '消息不能超过 4000 个字符'}, 400
    file_url = data.get('file_url')
    file_type = data.get('file_type')
    if file_url:
        if not isinstance(file_url, str) or not file_url.startswith('/uploads/') or file_type not in ('image', 'video'):
            return {'error': '附件无效'}, 400
        if HOSTED:
            with closing(connect_db()) as conn:
                valid = conn.execute('SELECT 1 FROM media WHERE id = ? AND owner_id = ? AND category = ?',
                                     (file_url.removeprefix('/uploads/'), sender_id, file_type)).fetchone()
            if not valid:
                return {'error': '附件无效'}, 400
    elif not content.strip():
        return {'error': '请输入消息内容'}, 400
    else:
        file_type = None
    msg_id, timestamp = save_message(sender_id, receiver_id, content, file_type, file_url)
    return {
        'id': msg_id, 'sender_id': sender_id, 'receiver_id': receiver_id, 'content': content,
        'file_type': file_type, 'file_url': file_url, 'timestamp': timestamp,
        'sender_nickname': sender['nickname'], 'sender_avatar': sender['avatar'],
    }, 201


@app.post('/api/messages/<receiver_id>')
def api_send_message(receiver_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': '消息格式无效'}), 400
    message, status = create_message({**data, 'receiver_id': receiver_id})
    if not HOSTED and status == 201:
        socketio.emit('receive_message', message, to=receiver_id)
    return jsonify(message), status


@socketio.on('send_message')
def handle_send_message(data):
    message, status = create_message(data)
    if status == 201:
        emit('receive_message', message, room=message['receiver_id'])
        emit('receive_message', message, room=message['sender_id'])
    return message


def create_friend_request(receiver_id):
    sender_id = session.get('user_id')
    if not sender_id:
        return {'success': False, 'error': '请先登录'}, 401
    sender = get_user_by_id(sender_id)
    if not sender or not isinstance(receiver_id, str) or receiver_id == sender_id or not get_user_by_id(receiver_id):
        return {'success': False, 'error': '用户不存在'}, 404
    if is_friend(sender_id, receiver_id):
        return {'success': False, 'error': '已经是好友'}, 409
    if has_pending_request(sender_id, receiver_id) or has_pending_request(receiver_id, sender_id):
        return {'success': False, 'error': '已有待处理的好友请求'}, 409
    request_id = str(uuid.uuid4())
    with closing(connect_db()) as conn, conn:
        conn.execute('INSERT INTO friend_requests (id, sender_id, receiver_id, status, created_at) VALUES (?, ?, ?, ?, ?)',
                     (request_id, sender_id, receiver_id, 'pending', datetime.now().isoformat()))
    return {'success': True, 'request_id': request_id, 'sender_id': sender_id,
            'sender_nickname': sender['nickname'], 'sender_avatar': sender['avatar']}, 201


@app.post('/api/friend-requests')
def api_send_friend_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'success': False, 'error': '请求格式无效'}), 400
    result, status = create_friend_request(data.get('receiver_id'))
    if not HOSTED and status == 201:
        socketio.emit('friend_request_notification', result, to=data['receiver_id'])
    return jsonify(result), status


@socketio.on('send_friend_request')
def handle_friend_request(data):
    result, status = create_friend_request(data.get('receiver_id'))
    emit('friend_request_response', result)
    if status == 201:
        emit('friend_request_notification', result, room=data['receiver_id'])

@app.route('/api/friends')
def api_get_friends():
    if 'user_id' not in session:
        return jsonify([])
    friends = get_friends(session['user_id'])
    return jsonify(friends)

@app.route('/api/friend-requests')
def api_get_friend_requests():
    if 'user_id' not in session:
        return jsonify([])
    requests = get_friend_requests(session['user_id'])
    return jsonify(requests)

@app.route('/api/friend-requests/count')
def api_get_friend_request_count():
    if 'user_id' not in session:
        return jsonify({'count': 0})
    requests = get_friend_requests(session['user_id'])
    return jsonify({'count': len(requests)})

@app.route('/api/friend-requests/<request_id>/accept', methods=['POST'])
def api_accept_friend_request(request_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    with closing(connect_db()) as conn, conn:
        row = conn.execute("""UPDATE friend_requests SET status = 'accepted'
                              WHERE id = ? AND receiver_id = ? AND status = 'pending'
                              RETURNING sender_id""", (request_id, session['user_id'])).fetchone()
        if not row:
            return jsonify({'success': False, 'error': '请求不存在或已处理'}), 409
        sender_id = row[0]
        conn.execute('INSERT INTO friendships (id, user1_id, user2_id, created_at) VALUES (?, ?, ?, ?)',
                     (str(uuid.uuid4()), session['user_id'], sender_id, datetime.now().isoformat()))

    if not HOSTED:
        receiver = get_user_by_id(session['user_id'])
        socketio.emit('friend_request_accepted', {
            'friend_id': session['user_id'],
            'friend_nickname': receiver.get('nickname'),
            'friend_avatar': receiver.get('avatar')
        }, to=sender_id)
    
    return jsonify({'success': True})

@app.route('/api/friend-requests/<request_id>/reject', methods=['POST'])
def api_reject_friend_request(request_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT * FROM friend_requests WHERE id = ? AND receiver_id = ? AND status = ?',
              (request_id, session['user_id'], 'pending'))
    request_data = c.fetchone()
    
    if not request_data:
        conn.close()
        return jsonify({'success': False, 'error': '请求不存在或已处理'})
    
    c.execute('UPDATE friend_requests SET status = ? WHERE id = ?', ('rejected', request_id))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/api/friends/<friend_id>', methods=['DELETE'])
def api_remove_friend(friend_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = connect_db()
    c = conn.cursor()
    c.execute('DELETE FROM friendships WHERE (user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?)',
              (session['user_id'], friend_id, friend_id, session['user_id']))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/api/search-users')
def api_search_users():
    if 'user_id' not in session:
        return jsonify([])
    
    query = request.args.get('q', '')
    if not query:
        return jsonify([])
    
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT id, username, nickname, avatar FROM users WHERE username LIKE ? OR nickname LIKE ?',
              (f'%{query}%', f'%{query}%'))
    users = []
    for row in c.fetchall():
        if row[0] != session['user_id']:
            users.append({
                'id': row[0],
                'username': row[1],
                'nickname': row[2],
                'avatar': row[3] if len(row) > 3 else None
            })
    conn.close()
    return jsonify(users)

@app.route('/api/messages/<receiver_id>')
def api_messages(receiver_id):
    if 'user_id' not in session:
        return jsonify([])
    try:
        messages = get_messages(session['user_id'], receiver_id)
        return jsonify(messages)
    except Exception as e:
        print(f'Error getting messages: {e}')
        return jsonify({'error': str(e)}), 500

# 管理后台路由
def get_admin(username):
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT * FROM admins WHERE username = ?', (username,))
    admin = c.fetchone()
    conn.close()
    if admin:
        return {'id': admin[0], 'username': admin[1], 'password': admin[2], 'created_at': admin[3]}
    return None

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        admin = get_admin(username)
        if verify_login(admin, password, is_admin=True):
            session['admin_id'] = admin['id']
            session['admin_username'] = admin['username']
            return redirect(url_for('admin_dashboard'))
        
        return render_template('admin_login.html', error='用户名或密码错误')
    
    if 'admin_id' in session:
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_username', None)
    return redirect(url_for('admin_login'))

@app.route('/admin')
def admin_dashboard():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin.html', admin_username=session.get('admin_username'))

@app.route('/api/admin/users')
def admin_get_users():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    with closing(connect_db()) as conn:
        rows = conn.execute(
            '''SELECT id, username, nickname, status, created_at, chat_enabled, upload_enabled, avatar
               FROM users ORDER BY created_at DESC'''
        ).fetchall()
    keys = ('id', 'username', 'nickname', 'status', 'created_at', 'chat_enabled', 'upload_enabled', 'avatar')
    return jsonify([dict(zip(keys, row)) for row in rows])

@app.route('/api/admin/users/<user_id>')
def admin_get_user(user_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    user = get_user_by_id(user_id)
    if user:
        return jsonify(user)
    return jsonify({'error': 'User not found'}), 404

@app.route('/api/admin/users/<user_id>', methods=['PUT'])
def admin_update_user(user_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    conn = connect_db()
    c = conn.cursor()
    
    updates = []
    params = []
    
    if 'nickname' in data:
        updates.append('nickname = ?')
        params.append(data['nickname'])
    if 'status' in data:
        updates.append('status = ?')
        params.append(data['status'])
    if 'chat_enabled' in data:
        updates.append('chat_enabled = ?')
        params.append(1 if data['chat_enabled'] else 0)
    if 'upload_enabled' in data:
        updates.append('upload_enabled = ?')
        params.append(1 if data['upload_enabled'] else 0)
    
    params.append(user_id)
    
    if updates:
        c.execute(f'UPDATE users SET {", ".join(updates)} WHERE id = ?', params)
        conn.commit()
    
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/users/<user_id>', methods=['DELETE'])
def admin_delete_user(user_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = connect_db()
    c = conn.cursor()
    c.execute('DELETE FROM users WHERE id = ?', (user_id,))
    c.execute('DELETE FROM messages WHERE sender_id = ? OR receiver_id = ?', (user_id, user_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/users/<user_id>/permissions', methods=['PUT'])
def admin_update_permissions(user_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    conn = connect_db()
    c = conn.cursor()
    c.execute('UPDATE users SET chat_enabled = ?, upload_enabled = ? WHERE id = ?',
              (1 if data.get('chat_enabled') else 0, 1 if data.get('upload_enabled') else 0, user_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/messages')
def admin_get_messages():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = connect_db()
    c = conn.cursor()
    c.execute('SELECT * FROM messages ORDER BY timestamp DESC LIMIT 100')
    messages = []
    for row in c.fetchall():
        messages.append({
            'id': row[0],
            'sender_id': row[1],
            'receiver_id': row[2],
            'content': row[3],
            'timestamp': row[4],
            'file_type': row[5] if len(row) > 5 else None,
            'file_url': row[6] if len(row) > 6 else None
        })
    conn.close()
    return jsonify(messages)

@app.route('/api/admin/messages/<msg_id>', methods=['DELETE'])
def admin_delete_message(msg_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = connect_db()
    c = conn.cursor()
    c.execute('DELETE FROM messages WHERE id = ?', (msg_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/admin/settings', methods=['PUT'])
def admin_update_settings():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    conn = connect_db()
    c = conn.cursor()
    
    try:
        c.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')
        
        settings = ['default_user_status', 'max_file_size', 'allowed_image_types', 'allowed_video_types']
        for key in settings:
            if key in data:
                c.execute('INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value', (key, str(data[key])))
        
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/admin/change-password', methods=['POST'])
def admin_change_password():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    current_password = data.get('currentPassword')
    new_password = data.get('newPassword')
    
    if not current_password or not new_password:
        return jsonify({'error': '请填写所有字段'}), 400
    
    if not isinstance(new_password, str) or len(new_password) < 12:
        return jsonify({'error': '新密码至少需要 12 个字符'}), 400
    
    admin = get_admin(session.get('admin_username'))
    if not admin:
        return jsonify({'error': '管理员不存在'}), 404
    
    if not verify_password(admin['password'], current_password):
        return jsonify({'error': '当前密码不正确'}), 400
    
    conn = connect_db()
    c = conn.cursor()
    c.execute('UPDATE admins SET password = ? WHERE id = ?',
              (generate_password_hash(new_password), admin['id']))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

if __name__ == '__main__':
    init_db()
    socketio.run(app, host='127.0.0.1', port=9999, allow_unsafe_werkzeug=True)
