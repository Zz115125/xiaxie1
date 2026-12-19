# -*- coding: utf-8 -*-
"""WSGI 入口（供 gunicorn / 云平台调用）
   用法: gunicorn wsgi:app
"""
from app import app, ensure_seed

# 线上首次启动时自动建表 + 写入测试账号
with app.app_context():
    ensure_seed()

if __name__ == "__main__":
    app.run()
