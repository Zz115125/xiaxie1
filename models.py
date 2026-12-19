# -*- coding: utf-8 -*-
"""暇写 - 数据库模型层 (Flask-SQLAlchemy)"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    """作家用户"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    phone = db.Column(db.String(11), unique=True, nullable=False)
    daily_goal = db.Column(db.Integer, default=2000)   # 每日码字目标
    created_at = db.Column(db.DateTime, default=datetime.now)

    books = db.relationship('Book', backref='author', lazy='dynamic')

    def to_dict(self):
        return {"id": self.id, "username": self.username, "phone": self.phone,
                "daily_goal": self.daily_goal}


class Book(db.Model):
    """书籍"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(64), nullable=False)
    intro = db.Column(db.String(255), default="")
    cover_color = db.Column(db.String(16), default="#FFC93C")  # 芒果黄
    genre = db.Column(db.String(32), default="未分类")
    status = db.Column(db.String(8), default="连载")   # 连载 / 完结
    is_fav = db.Column(db.Boolean, default=False)
    word_count = db.Column(db.Integer, default=0)
    deleted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    volumes = db.relationship('Volume', backref='book', lazy='dynamic',
                              order_by='Volume.sort')

    def to_dict(self):
        return {"id": self.id, "title": self.title, "intro": self.intro,
                "cover_color": self.cover_color, "genre": self.genre,
                "status": self.status, "is_fav": self.is_fav,
                "word_count": self.word_count, "deleted": self.deleted}


class Volume(db.Model):
    """卷"""
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    name = db.Column(db.String(64), default="第一卷")
    sort = db.Column(db.Integer, default=0)

    chapters = db.relationship('Chapter', backref='volume', lazy='dynamic',
                                order_by='Chapter.sort')

    def to_dict(self):
        return {"id": self.id, "name": self.name, "sort": self.sort,
                "book_id": self.book_id}


class Chapter(db.Model):
    """章节（写作编辑器主体）"""
    id = db.Column(db.Integer, primary_key=True)
    volume_id = db.Column(db.Integer, db.ForeignKey('volume.id'), nullable=False)
    title = db.Column(db.String(128), default="未命名章节")
    content = db.Column(db.Text, default="")
    word_count = db.Column(db.Integer, default=0)
    sort = db.Column(db.Integer, default=0)
    deleted = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self, with_content=False):
        d = {"id": self.id, "title": self.title, "word_count": self.word_count,
             "sort": self.sort, "volume_id": self.volume_id,
             "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M"),
             "deleted": self.deleted}
        if with_content:
            d["content"] = self.content
        return d


class Character(db.Model):
    """人物设定卡"""
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    name = db.Column(db.String(32), nullable=False)
    role = db.Column(db.String(32), default="")        # 身份
    personality = db.Column(db.String(128), default="")
    appearance = db.Column(db.String(128), default="")
    relation = db.Column(db.String(128), default="")
    note = db.Column(db.String(255), default="")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "role": self.role,
                "personality": self.personality, "appearance": self.appearance,
                "relation": self.relation, "note": self.note, "book_id": self.book_id}


class Outline(db.Model):
    """故事线 / 卷纲"""
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    kind = db.Column(db.String(8), default="情节")   # 卷纲 / 情节
    content = db.Column(db.String(255), default="")
    sort = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "content": self.content,
                "sort": self.sort, "book_id": self.book_id}


class WritingLog(db.Model):
    """每日写作字数统计（ECharts 数据源）"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapter.id'), nullable=False)
    date = db.Column(db.String(10), nullable=False)   # YYYY-MM-DD
    added_words = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {"date": self.date, "added_words": self.added_words}
