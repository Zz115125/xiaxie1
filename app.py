# -*- coding: utf-8 -*-
"""暇写 - Flask 主程序 (M0~M4 后端)"""
import os
import re
from datetime import datetime, date
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, g
from sqlalchemy import inspect, or_, text

from models import db, User, Book, Volume, Chapter, Character, Outline, WritingLog


def create_app():
    """应用工厂：本地开发与线上部署共用"""
    app = Flask(__name__)
    # 线上必须通过环境变量注入 SECRET_KEY；本地未设置时用开发兜底值
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'xiaxie-dev-only-secret-key'
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL', 'sqlite:///xiaxie.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = os.environ.get('COOKIE_SECURE', '0') == '1'
    db.init_app(app)
    return app


app = create_app()

MANGO_COLORS = ["#FFC93C", "#FF9F45", "#FF6B6B", "#6BCB77", "#4D96FF", "#9D65C9"]


# ---------- 工具 ----------
def current_user():
    if 'user_id' not in session:
        return None
    if not hasattr(g, 'current_user'):
        g.current_user = User.query.get(session['user_id'])
    return g.current_user


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or not u.is_active or session.get('auth_version') != u.auth_version:
            session.clear()
            if request.path.startswith('/api/'):
                return jsonify({"ok": False, "msg": "登录已失效，请重新登录"}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            u = current_user()
            if not u or not u.is_active or session.get('auth_version') != u.auth_version:
                session.clear()
                if request.path.startswith('/api/'):
                    return jsonify({"ok": False, "msg": "登录已失效，请重新登录"}), 401
                return redirect(url_for('login'))
            if u.role != role:
                if request.path.startswith('/api/'):
                    return jsonify({"ok": False, "msg": "无权限执行此操作"}), 403
                return redirect(url_for('admin_dashboard' if u.role == 'admin' else 'workbench'))
            return f(*args, **kwargs)
        return wrapper
    return decorator


writer_required = role_required('writer')
admin_required = role_required('admin')


def book_suspended_response(book):
    if book.is_suspended:
        reason = f"：{book.suspend_reason}" if book.suspend_reason else ""
        return jsonify({"ok": False, "msg": "作品已被管理员下架，当前为只读状态" + reason}), 403
    return None


def count_words(text):
    """统计字数：中文字符 + 连续字母数字算一个词"""
    if not text:
        return 0
    cn = len(re.findall(r'[\u4e00-\u9fff]', text))
    words = len(re.findall(r'[A-Za-z0-9]+', text))
    return cn + words


def today_str():
    return date.today().strftime("%Y-%m-%d")


# ---------- 页面路由 ----------
@app.route('/')
def index():
    u = current_user()
    if u and u.is_active and session.get('auth_version') == u.auth_version:
        return redirect(url_for('admin_dashboard' if u.role == 'admin' else 'workbench'))
    session.clear()
    return redirect(url_for('login'))


@app.route('/login')
def login():
    return render_template('login.html')


@app.route('/workbench')
@writer_required
def workbench():
    return render_template('workbench.html', user=current_user())


@app.route('/library')
@writer_required
def library():
    return render_template('library.html')


@app.route('/editor')
@writer_required
def editor():
    return render_template('editor.html')


@app.route('/outline')
@writer_required
def outline_page():
    return render_template('outline.html')


@app.route('/stats')
@writer_required
def stats_page():
    return render_template('stats.html')


@app.route('/trash')
@writer_required
def trash_page():
    return render_template('trash.html')


@app.route('/admin')
@admin_required
def admin_dashboard():
    return render_template('admin/dashboard.html', user=current_user())


@app.route('/admin/users')
@admin_required
def admin_users():
    return render_template('admin/users.html', user=current_user())


@app.route('/admin/books')
@admin_required
def admin_books():
    return render_template('admin/books.html', user=current_user())


# ---------- 认证接口 ----------
@app.route('/api/register', methods=['POST'])
def api_register():
    d = request.get_json(force=True)
    username, phone, pwd = d.get('username', ''), d.get('phone', ''), d.get('password', '')
    if not isinstance(username, str) or not isinstance(phone, str) or not isinstance(pwd, str):
        return jsonify({"ok": False, "msg": "输入内容格式不正确"}), 400
    username, phone = username.strip(), phone.strip()
    if not username:
        return jsonify({"ok": False, "msg": "用户名不能为空"})
    if len(username) > 32:
        return jsonify({"ok": False, "msg": "笔名不能超过32个字"})
    if not re.fullmatch(r'1\d{10}', phone):
        return jsonify({"ok": False, "msg": "手机号须为11位且以1开头"})
    if len(pwd) < 6:
        return jsonify({"ok": False, "msg": "密码至少6位"})
    if len(pwd) > 128:
        return jsonify({"ok": False, "msg": "密码不能超过128位"})
    if User.query.filter_by(phone=phone).first():
        return jsonify({"ok": False, "msg": "该手机号已注册"})
    if User.query.filter_by(username=username).first():
        return jsonify({"ok": False, "msg": "该笔名已被使用，请换一个"})
    u = User(username=username, phone=phone, password_hash=generate_password_hash(pwd),
             role='writer', is_active=True)
    db.session.add(u)
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/login', methods=['POST'])
def api_login():
    d = request.get_json(force=True)
    phone = (d.get('phone') or '').strip() if isinstance(d.get('phone'), str) else ''
    pwd = d.get('password') if isinstance(d.get('password'), str) else ''
    want_role = d.get('role')
    u = User.query.filter_by(phone=phone).first()
    if not u or not check_password_hash(u.password_hash, pwd):
        return jsonify({"ok": False, "msg": "手机号或密码错误"})
    if not u.is_active:
        return jsonify({"ok": False, "msg": "账号已被禁用，请联系管理员"}), 403
    if want_role in ('writer', 'admin') and u.role != want_role:
        label = '管理员' if want_role == 'admin' else '作家'
        return jsonify({"ok": False, "msg": f"该手机号不是{label}账号，请切换到正确的登录入口"}), 403
    session.clear()
    session['user_id'] = u.id
    session['auth_version'] = u.auth_version
    target = 'admin_dashboard' if u.role == 'admin' else 'workbench'
    return jsonify({"ok": True, "role": u.role, "redirect": url_for(target)})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route('/api/me')
@login_required
def api_me():
    return jsonify(current_user().to_dict())


# ---------- 书籍 ----------
@app.route('/api/books', methods=['GET', 'POST'])
@writer_required
def api_books():
    uid = session['user_id']
    if request.method == 'POST':
        d = request.get_json(force=True)
        b = Book(user_id=uid, title=d.get('title', '未命名的书').strip() or '未命名的书',
                 intro=d.get('intro', ''), genre=d.get('genre', '未分类'),
                 status=d.get('status', '连载'),
                 cover_color=MANGO_COLORS[0])  # 固定用第一个芒果色，不轮询
        db.session.add(b)
        db.session.flush()
        v = Volume(book_id=b.id, name="第一卷")
        db.session.add(v)
        db.session.commit()
        return jsonify({"ok": True, "book": b.to_dict()})
    # GET：默认只返回未删除的
    only_deleted = request.args.get('deleted') == '1'
    books = Book.query.filter_by(user_id=uid, deleted=only_deleted).order_by(Book.is_fav.desc(), Book.id.desc()).all()
    return jsonify({"ok": True, "books": [b.to_dict() for b in books]})


@app.route('/api/books/<int:bid>', methods=['PUT', 'DELETE'])
@writer_required
def api_book_detail(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
    blocked = book_suspended_response(b)
    if blocked:
        return blocked
    if request.method == 'PUT':
        d = request.get_json(force=True)
        for k in ('title', 'intro', 'genre', 'status'):
            if k in d:
                setattr(b, k, d[k])
        if 'is_fav' in d:
            b.is_fav = bool(d['is_fav'])
        if 'restore' in d:      # 回收站还原：书和所属章节一起恢复
            b.deleted = False
            b.deleted_by_admin = False
            for v in b.volumes:
                for c in v.chapters:
                    c.deleted = False
        db.session.commit()
        return jsonify({"ok": True, "book": b.to_dict()})
    # DELETE
    b.deleted = True
    b.deleted_by_admin = False
    for v in b.volumes:
        for c in v.chapters:
            c.deleted = True
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/books/<int:bid>/purge', methods=['DELETE'])
@writer_required
def api_book_purge(bid):
    """彻底删除回收站中的书：章节、卷、写作日志一并清除，不可恢复"""
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b or not b.deleted:
        return jsonify({"ok": False, "msg": "只能彻底删除回收站中的作品"}), 404
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，请联系管理员处理"}), 403
    try:
        chapters = [c for v in b.volumes for c in v.chapters]
        chapter_ids = [c.id for c in chapters]
        if chapter_ids:
            WritingLog.query.filter(WritingLog.chapter_id.in_(chapter_ids)).delete(synchronize_session=False)
        for c in chapters:
            db.session.delete(c)
        for v in b.volumes:
            db.session.delete(v)
        db.session.delete(b)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"ok": False, "msg": "删除失败，请稍后重试"}), 500
    return jsonify({"ok": True})


@app.route('/api/books/<int:bid>/volumes', methods=['POST'])
@writer_required
def api_add_volume(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
    blocked = book_suspended_response(b)
    if blocked:
        return blocked
    d = request.get_json(force=True)
    v = Volume(book_id=bid, name=d.get('name', '新卷'), sort=Volume.query.filter_by(book_id=bid).count())
    db.session.add(v)
    db.session.commit()
    return jsonify({"ok": True, "volume": v.to_dict()})


@app.route('/api/books/<int:bid>/chapters', methods=['GET', 'POST'])
@writer_required
def api_book_chapters(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    if request.method == 'POST':
        if b.deleted_by_admin:
            return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
        blocked = book_suspended_response(b)
        if blocked:
            return blocked
        d = request.get_json(force=True)
        v = b.volumes.first()
        if d.get('volume_id'):
            v = Volume.query.filter_by(id=d['volume_id'], book_id=bid).first() or v
        c = Chapter(volume_id=v.id, title=d.get('title', '第一章'), content="",
                    sort=Chapter.query.filter_by(volume_id=v.id).count())
        db.session.add(c)
        db.session.commit()
        return jsonify({"ok": True, "chapter": c.to_dict()})
    # GET：返回卷-章树
    tree = []
    for v in b.volumes:
        tree.append({**v.to_dict(),
                     "chapters": [c.to_dict() for c in v.chapters if not c.deleted]})
    return jsonify({"ok": True, "tree": tree})


@app.route('/api/chapters/<int:cid>', methods=['GET', 'PUT', 'DELETE'])
@writer_required
def api_chapter_detail(cid):
    c = Chapter.query.get_or_404(cid)
    v = Volume.query.get(c.volume_id)
    b = Book.query.filter_by(id=v.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'GET':
        return jsonify({"ok": True, "chapter": c.to_dict(with_content=True)})
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
    blocked = book_suspended_response(b)
    if blocked:
        return blocked
    if request.method == 'DELETE':
        d = request.get_json(silent=True) or {}
        if d.get('restore') or request.args.get('restore'):
            c.deleted = False
        else:
            c.deleted = True
        db.session.commit()
        return jsonify({"ok": True})
    # PUT：保存正文
    d = request.get_json(force=True)
    old_wc = c.word_count
    if 'title' in d:
        c.title = d['title']
    if 'content' in d:
        c.content = d['content']
        new_wc = count_words(d['content'])
        diff = new_wc - old_wc
        c.word_count = new_wc
        # 更新书籍总字数
        total = 0
        for vv in b.volumes:
            for cc in vv.chapters:
                total += cc.word_count or 0
        b.word_count = total
        # 记一笔当日写作日志（含减少，统计按净增计算）
        if diff != 0:
            log = WritingLog(user_id=b.user_id, chapter_id=c.id, date=today_str(), added_words=diff)
            db.session.add(log)
    db.session.commit()
    return jsonify({"ok": True, "word_count": c.word_count})


# ---------- 人物卡 & 故事线 ----------
@app.route('/api/books/<int:bid>/characters', methods=['GET', 'POST'])
@writer_required
def api_characters(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'POST':
        if b.deleted_by_admin:
            return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
        blocked = book_suspended_response(b)
        if blocked:
            return blocked
        d = request.get_json(force=True)
        c = Character(book_id=bid, name=d.get('name', '新人物'), role=d.get('role', ''),
                      personality=d.get('personality', ''), appearance=d.get('appearance', ''),
                      relation=d.get('relation', ''), note=d.get('note', ''))
        db.session.add(c)
        db.session.commit()
        return jsonify({"ok": True, "character": c.to_dict()})
    rows = Character.query.filter_by(book_id=bid).all()
    return jsonify({"ok": True, "characters": [r.to_dict() for r in rows]})


@app.route('/api/characters/<int:cid>', methods=['PUT', 'DELETE'])
@writer_required
def api_character_detail(cid):
    c = Character.query.get_or_404(cid)
    b = Book.query.filter_by(id=c.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
    blocked = book_suspended_response(b)
    if blocked:
        return blocked
    if request.method == 'DELETE':
        db.session.delete(c)
    else:
        d = request.get_json(force=True)
        for k in ('name', 'role', 'personality', 'appearance', 'relation', 'note'):
            if k in d:
                setattr(c, k, d[k])
        db.session.commit()
        return jsonify({"ok": True, "character": c.to_dict()})
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/books/<int:bid>/outlines', methods=['GET', 'POST'])
@writer_required
def api_outlines(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'POST':
        if b.deleted_by_admin:
            return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
        blocked = book_suspended_response(b)
        if blocked:
            return blocked
        d = request.get_json(force=True)
        o = Outline(book_id=bid, kind=d.get('kind', '情节'), content=d.get('content', ''),
                    sort=Outline.query.filter_by(book_id=bid).count())
        db.session.add(o)
        db.session.commit()
        return jsonify({"ok": True, "outline": o.to_dict()})
    rows = Outline.query.filter_by(book_id=bid).order_by(Outline.sort).all()
    return jsonify({"ok": True, "outlines": [r.to_dict() for r in rows]})


@app.route('/api/outlines/<int:oid>', methods=['DELETE'])
@writer_required
def api_outline_detail(oid):
    o = Outline.query.get_or_404(oid)
    b = Book.query.filter_by(id=o.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if b.deleted_by_admin:
        return jsonify({"ok": False, "msg": "该作品由管理员移入回收站，只能由管理员恢复"}), 403
    blocked = book_suspended_response(b)
    if blocked:
        return blocked
    db.session.delete(o)
    db.session.commit()
    return jsonify({"ok": True})


# ---------- 统计 ----------
@app.route('/api/stats/daily')
@writer_required
def api_stats_daily():
    uid = session['user_id']
    days = []
    added = []
    from datetime import timedelta
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).strftime("%Y-%m-%d")
        days.append(d[5:])   # MM-DD
        total = db.session.query(db.func.coalesce(db.func.sum(WritingLog.added_words), 0))\
            .filter_by(user_id=uid, date=d).scalar()
        added.append(max(0, total))   # 净增为负的日期按 0 展示
    today_total = db.session.query(db.func.coalesce(db.func.sum(WritingLog.added_words), 0))\
        .filter_by(user_id=uid, date=today_str()).scalar()
    today_total = max(0, today_total)
    u = User.query.get(uid)
    cum = db.session.query(db.func.coalesce(db.func.sum(Book.word_count), 0))\
        .filter_by(user_id=uid, deleted=False).scalar()
    return jsonify({"ok": True, "days": days, "added": added,
                    "today_words": today_total, "goal": u.daily_goal, "cum_words": cum})


# ---------- 管理员接口 ----------
def admin_user_dict(user):
    books = Book.query.filter_by(user_id=user.id).all()
    visible_books = [b for b in books if not b.deleted]
    return {**user.to_dict(),
            "book_count": len(visible_books),
            "total_book_count": len(books),
            "word_count": sum(b.word_count or 0 for b in visible_books)}


def admin_book_dict(book):
    return {**book.to_dict(),
            "author_name": book.author.username,
            "author_phone": book.author.phone,
            "chapter_count": sum(v.chapters.count() for v in book.volumes)}


@app.route('/api/admin/overview')
@admin_required
def api_admin_overview():
    writers = User.query.filter_by(role='writer')
    writer_total = writers.count()
    books = Book.query.all()
    normal_books = [b for b in books if not b.deleted]
    recent_writers = writers.order_by(User.created_at.desc()).limit(5).all()
    recent_books = Book.query.filter_by(deleted=False).order_by(Book.created_at.desc()).limit(5).all()
    return jsonify({"ok": True, "overview": {
        "writer_total": writer_total,
        "active_writers": writers.filter_by(is_active=True).count(),
        "disabled_writers": writer_total - writers.filter_by(is_active=True).count(),
        "book_total": len(normal_books),
        "deleted_books": len(books) - len(normal_books),
        "chapter_total": Chapter.query.count(),
        "word_total": sum(b.word_count or 0 for b in normal_books),
        "recent_writers": [admin_user_dict(u) for u in recent_writers],
        "recent_books": [admin_book_dict(b) for b in recent_books]
    }})


@app.route('/api/admin/users')
@admin_required
def api_admin_users():
    query = User.query.filter_by(role='writer')
    q = request.args.get('q', '').strip()
    status = request.args.get('status', '')
    if q:
        query = query.filter(or_(User.username.contains(q), User.phone.contains(q)))
    if status == 'active':
        query = query.filter_by(is_active=True)
    elif status == 'disabled':
        query = query.filter_by(is_active=False)
    users = query.order_by(User.id.desc()).all()
    return jsonify({"ok": True, "users": [admin_user_dict(u) for u in users]})


@app.route('/api/admin/users/<int:uid>/status', methods=['PATCH'])
@admin_required
def api_admin_user_status(uid):
    u = User.query.filter_by(id=uid, role='writer').first()
    if not u:
        return jsonify({"ok": False, "msg": "作家不存在"}), 404
    d = request.get_json(force=True)
    active = d.get('active')
    if not isinstance(active, bool):
        return jsonify({"ok": False, "msg": "账号状态不正确"}), 400
    u.is_active = active
    u.auth_version = (u.auth_version or 0) + 1
    db.session.commit()
    return jsonify({"ok": True, "user": admin_user_dict(u)})


@app.route('/api/admin/users/<int:uid>/password', methods=['POST'])
@admin_required
def api_admin_user_password(uid):
    u = User.query.filter_by(id=uid, role='writer').first()
    if not u:
        return jsonify({"ok": False, "msg": "作家不存在"}), 404
    d = request.get_json(force=True)
    password = d.get('password', '')
    if not isinstance(password, str) or len(password) < 6:
        return jsonify({"ok": False, "msg": "临时密码至少6位"}), 400
    u.password_hash = generate_password_hash(password)
    u.auth_version = (u.auth_version or 0) + 1
    db.session.commit()
    return jsonify({"ok": True, "msg": "密码已重置，作家需使用临时密码重新登录"})


@app.route('/api/admin/users/<int:uid>', methods=['DELETE'])
@admin_required
def api_admin_user_delete(uid):
    u = User.query.filter_by(id=uid, role='writer').first()
    if not u:
        return jsonify({"ok": False, "msg": "作家不存在"}), 404
    if Book.query.filter_by(user_id=uid).count():
        return jsonify({"ok": False, "msg": "该作家名下仍有作品（含回收站），只能禁用"}), 400
    WritingLog.query.filter_by(user_id=uid).delete()
    db.session.delete(u)
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/admin/books')
@admin_required
def api_admin_books():
    query = Book.query.join(User, Book.user_id == User.id)
    q = request.args.get('q', '').strip()
    status = request.args.get('status', '')
    deleted = request.args.get('deleted', '')
    suspended = request.args.get('suspended', '')
    if q:
        query = query.filter(or_(Book.title.contains(q), User.username.contains(q)))
    if status:
        query = query.filter(Book.status == status)
    if deleted in ('0', '1'):
        query = query.filter(Book.deleted == (deleted == '1'))
    if suspended in ('0', '1'):
        query = query.filter(Book.is_suspended == (suspended == '1'))
    books = query.order_by(Book.id.desc()).all()
    return jsonify({"ok": True, "books": [admin_book_dict(b) for b in books]})


@app.route('/api/admin/books/<int:bid>')
@admin_required
def api_admin_book_detail(bid):
    b = Book.query.get_or_404(bid)
    tree = []
    for v in b.volumes:
        tree.append({**v.to_dict(),
                     "chapters": [c.to_dict(with_content=True) for c in v.chapters]})
    return jsonify({"ok": True, "book": admin_book_dict(b), "tree": tree})


@app.route('/api/admin/books/<int:bid>/suspension', methods=['PATCH'])
@admin_required
def api_admin_book_suspension(bid):
    b = Book.query.get_or_404(bid)
    if b.deleted:
        return jsonify({"ok": False, "msg": "回收站中的作品不能下架或恢复下架"}), 400
    d = request.get_json(force=True)
    suspended = d.get('suspended')
    reason = d.get('reason', '').strip()
    if not isinstance(suspended, bool):
        return jsonify({"ok": False, "msg": "作品状态不正确"}), 400
    if suspended and not reason:
        return jsonify({"ok": False, "msg": "请填写下架原因"}), 400
    if len(reason) > 255:
        return jsonify({"ok": False, "msg": "下架原因不能超过255字"}), 400
    b.is_suspended = suspended
    b.suspend_reason = reason if suspended else ''
    db.session.commit()
    return jsonify({"ok": True, "book": admin_book_dict(b)})


@app.route('/api/admin/books/<int:bid>/trash', methods=['PATCH'])
@admin_required
def api_admin_book_trash(bid):
    b = Book.query.get_or_404(bid)
    d = request.get_json(force=True)
    deleted = d.get('deleted')
    if not isinstance(deleted, bool):
        return jsonify({"ok": False, "msg": "回收站状态不正确"}), 400
    b.deleted = deleted
    b.deleted_by_admin = deleted
    if not deleted:
        b.is_suspended = False
        b.suspend_reason = ''
    for v in b.volumes:
        for c in v.chapters:
            c.deleted = deleted
    db.session.commit()
    return jsonify({"ok": True, "book": admin_book_dict(b)})


# ---------- 初始化 ----------
@app.cli.command('init-db')
def init_db():
    ensure_seed()


def ensure_schema():
    """建表并为旧 SQLite 数据库补充字段，可重复执行且不清空数据"""
    db.create_all()
    migrations = {
        'user': {
            'role': "VARCHAR(16) NOT NULL DEFAULT 'writer'",
            'is_active': "BOOLEAN NOT NULL DEFAULT 1",
            'auth_version': "INTEGER NOT NULL DEFAULT 1"
        },
        'book': {
            'deleted_by_admin': "BOOLEAN NOT NULL DEFAULT 0",
            'is_suspended': "BOOLEAN NOT NULL DEFAULT 0",
            'suspend_reason': "VARCHAR(255) NOT NULL DEFAULT ''"
        }
    }
    inspector = inspect(db.engine)
    for table, columns in migrations.items():
        existing = {column['name'] for column in inspector.get_columns(table)}
        for name, definition in columns.items():
            if name not in existing:
                db.session.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}'))
    db.session.commit()


def ensure_seed():
    """升级数据结构并初始化作家测试账号、环境变量配置的管理员"""
    ensure_schema()
    if not User.query.filter_by(phone='13800000000').first():
        u = User(username="作家A", phone="13800000000",
                 password_hash=generate_password_hash("123456"), role='writer')
        db.session.add(u)
        db.session.commit()

    admin_phone = os.environ.get('ADMIN_PHONE', '').strip()
    admin_password = os.environ.get('ADMIN_PASSWORD', '')
    if bool(admin_phone) != bool(admin_password):
        raise RuntimeError('ADMIN_PHONE 和 ADMIN_PASSWORD 必须同时设置')
    if admin_phone:
        if not re.fullmatch(r'1\d{10}', admin_phone) or len(admin_password) < 6:
            raise RuntimeError('管理员手机号须为11位且以1开头，密码至少6位')
        admin = User.query.filter_by(phone=admin_phone).first()
        if admin and admin.role != 'admin':
            raise RuntimeError('ADMIN_PHONE 已被普通作家账号使用，请更换手机号')
        if not admin:
            admin_name = os.environ.get('ADMIN_NAME', '管理员').strip() or '管理员'
            # 避免与已有作家笔名冲突导致 username 唯一约束报错
            if User.query.filter_by(username=admin_name).first():
                admin_name = admin_name + '_adm'
                suffix = 2
                while User.query.filter_by(username=admin_name).first():
                    admin_name = f"{admin_name}{suffix}"
                    suffix += 1
            admin = User(username=admin_name,
                         phone=admin_phone,
                         password_hash=generate_password_hash(admin_password),
                         role='admin', is_active=True)
            db.session.add(admin)
        else:
            admin.is_active = True
            if not check_password_hash(admin.password_hash, admin_password):
                admin.password_hash = generate_password_hash(admin_password)
                admin.auth_version = (admin.auth_version or 0) + 1
        db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        ensure_seed()
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'   # 默认关闭；本地调试可设 FLASK_DEBUG=1
    app.run(host='0.0.0.0', port=port, debug=debug)
