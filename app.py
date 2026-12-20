# -*- coding: utf-8 -*-
"""暇写 - Flask 主程序 (M0~M4 后端)"""
import os
import re
from datetime import datetime, date
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, session, jsonify

from models import db, User, Book, Volume, Chapter, Character, Outline, WritingLog


def create_app():
    """应用工厂：本地开发与线上部署共用"""
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'xiaxie-secret-key-2026')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL', 'sqlite:///xiaxie.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app


app = create_app()

MANGO_COLORS = ["#FFC93C", "#FF9F45", "#FF6B6B", "#6BCB77", "#4D96FF", "#9D65C9"]


# ---------- 工具 ----------
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({"ok": False, "msg": "未登录"}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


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
    if 'user_id' in session:
        return redirect(url_for('workbench'))
    return redirect(url_for('login'))


@app.route('/login')
def login():
    return render_template('login.html')


@app.route('/workbench')
@login_required
def workbench():
    return render_template('workbench.html', user=User.query.get(session['user_id']))


@app.route('/library')
@login_required
def library():
    return render_template('library.html')


@app.route('/editor')
@login_required
def editor():
    return render_template('editor.html')


@app.route('/outline')
@login_required
def outline_page():
    return render_template('outline.html')


@app.route('/stats')
@login_required
def stats_page():
    return render_template('stats.html')


@app.route('/trash')
@login_required
def trash_page():
    return render_template('trash.html')


# ---------- 认证接口 ----------
@app.route('/api/register', methods=['POST'])
def api_register():
    d = request.get_json(force=True)
    username, phone, pwd = d.get('username', '').strip(), d.get('phone', '').strip(), d.get('password', '')
    if not username:
        return jsonify({"ok": False, "msg": "用户名不能为空"})
    if not re.fullmatch(r'1\d{10}', phone):
        return jsonify({"ok": False, "msg": "手机号须为11位且以1开头"})
    if len(pwd) < 6:
        return jsonify({"ok": False, "msg": "密码至少6位"})
    if User.query.filter_by(phone=phone).first():
        return jsonify({"ok": False, "msg": "该手机号已注册"})
    u = User(username=username, phone=phone, password_hash=generate_password_hash(pwd))
    db.session.add(u)
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/login', methods=['POST'])
def api_login():
    d = request.get_json(force=True)
    phone, pwd = d.get('phone', '').strip(), d.get('password', '')
    u = User.query.filter_by(phone=phone).first()
    if not u or not check_password_hash(u.password_hash, pwd):
        return jsonify({"ok": False, "msg": "手机号或密码错误"})
    session['user_id'] = u.id
    return jsonify({"ok": True})


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route('/api/me')
@login_required
def api_me():
    return jsonify(User.query.get(session['user_id']).to_dict())


# ---------- 书籍 ----------
@app.route('/api/books', methods=['GET', 'POST'])
@login_required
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
@login_required
def api_book_detail(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    if request.method == 'PUT':
        d = request.get_json(force=True)
        for k in ('title', 'intro', 'genre', 'status'):
            if k in d:
                setattr(b, k, d[k])
        if 'is_fav' in d:
            b.is_fav = bool(d['is_fav'])
        if 'restore' in d:      # 回收站还原：书和所属章节一起恢复
            b.deleted = False
            for v in b.volumes:
                for c in v.chapters:
                    c.deleted = False
        db.session.commit()
        return jsonify({"ok": True, "book": b.to_dict()})
    # DELETE
    b.deleted = True
    for v in b.volumes:
        for c in v.chapters:
            c.deleted = True
    db.session.commit()
    return jsonify({"ok": True})


@app.route('/api/books/<int:bid>/volumes', methods=['POST'])
@login_required
def api_add_volume(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    d = request.get_json(force=True)
    v = Volume(book_id=bid, name=d.get('name', '新卷'), sort=Volume.query.filter_by(book_id=bid).count())
    db.session.add(v)
    db.session.commit()
    return jsonify({"ok": True, "volume": v.to_dict()})


@app.route('/api/books/<int:bid>/chapters', methods=['GET', 'POST'])
@login_required
def api_book_chapters(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "书籍不存在"}), 404
    if request.method == 'POST':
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
@login_required
def api_chapter_detail(cid):
    c = Chapter.query.get_or_404(cid)
    v = Volume.query.get(c.volume_id)
    b = Book.query.filter_by(id=v.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'GET':
        return jsonify({"ok": True, "chapter": c.to_dict(with_content=True)})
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
        # 记一笔当日写作日志
        if diff > 0:
            log = WritingLog(user_id=b.user_id, chapter_id=c.id, date=today_str(), added_words=diff)
            db.session.add(log)
    db.session.commit()
    return jsonify({"ok": True, "word_count": c.word_count})


# ---------- 人物卡 & 故事线 ----------
@app.route('/api/books/<int:bid>/characters', methods=['GET', 'POST'])
@login_required
def api_characters(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'POST':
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
@login_required
def api_character_detail(cid):
    c = Character.query.get_or_404(cid)
    b = Book.query.filter_by(id=c.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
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
@login_required
def api_outlines(bid):
    b = Book.query.filter_by(id=bid, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    if request.method == 'POST':
        d = request.get_json(force=True)
        o = Outline(book_id=bid, kind=d.get('kind', '情节'), content=d.get('content', ''),
                    sort=Outline.query.filter_by(book_id=bid).count())
        db.session.add(o)
        db.session.commit()
        return jsonify({"ok": True, "outline": o.to_dict()})
    rows = Outline.query.filter_by(book_id=bid).order_by(Outline.sort).all()
    return jsonify({"ok": True, "outlines": [r.to_dict() for r in rows]})


@app.route('/api/outlines/<int:oid>', methods=['DELETE'])
@login_required
def api_outline_detail(oid):
    o = Outline.query.get_or_404(oid)
    b = Book.query.filter_by(id=o.book_id, user_id=session['user_id']).first()
    if not b:
        return jsonify({"ok": False, "msg": "无权限"}), 403
    db.session.delete(o)
    db.session.commit()
    return jsonify({"ok": True})


# ---------- 统计 ----------
@app.route('/api/stats/daily')
@login_required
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
        added.append(total)
    today_total = db.session.query(db.func.coalesce(db.func.sum(WritingLog.added_words), 0))\
        .filter_by(user_id=uid, date=today_str()).scalar()
    u = User.query.get(uid)
    cum = db.session.query(db.func.coalesce(db.func.sum(Book.word_count), 0)).filter_by(user_id=uid).scalar()
    return jsonify({"ok": True, "days": days, "added": added,
                    "today_words": today_total, "goal": u.daily_goal, "cum_words": cum})


# ---------- 初始化 ----------
@app.cli.command('init-db')
def init_db():
    db.create_all()


def ensure_seed():
    """建表并内置测试账号（幂等）"""
    db.create_all()
    if not User.query.filter_by(phone='13800000000').first():
        u = User(username="作家A", phone="13800000000",
                 password_hash=generate_password_hash("123456"))
        db.session.add(u)
        db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        ensure_seed()
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', '1') == '1'   # 生产设 FLASK_DEBUG=0
    app.run(host='0.0.0.0', port=port, debug=debug)
