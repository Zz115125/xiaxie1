# 暇写 · 在线写作系统

> 写作家的工作台 —— 建书、分卷分章、在线码字（自动保存）、人物设定、写作统计、回收站。
> 参考产品：起点作家助手 / 墨者写作。技术栈：Python + Flask + SQLite + 原生 HTML/CSS/JS。

---

## 一、运行方法

```bash
cd xiaxie
pip install -r requirements.txt
python app.py
```
浏览器打开：**http://127.0.0.1:5000**

**测试账号**：手机号 `13800000000`，密码 `123456`（也可自行注册新账号）。

---

## 二、页面清单（左侧导航切换）

| 页面 | 路由 | 功能 |
|---|---|---|
| 登录/注册 | `/login` | 手机号注册登录，JS 表单校验 |
| 工作台 | `/workbench` | 今日目标进度、最近在写的书 |
| 作品库 | `/library` | 书籍卡片、搜索/筛选、收藏、新建 |
| 写作编辑器 | `/editor` | 实时字数、自动保存（localStorage 兜底）、上下章 |
| 大纲设定 | `/outline` | 人物卡、故事线 tab 切换 |
| 写作统计 | `/stats` | ECharts 近7天码字趋势、目标完成率 |
| 回收站 | `/trash` | 软删除书籍的还原/彻底删除 |

---

## 三、已完成的课程要求逐条对照

| 课程要求 | 本项目实现 |
|---|---|
| 至少4个页面、导航互跳 | 7 个页面，左侧导航 |
| 语义化标签 + alt | header/nav/main/section/aside，封面用色块无需外部图 |
| 公共样式统一 | 所有页面共用 `static/css/style.css` |
| CSS3（圆角/阴影/过渡） | 卡片圆角阴影、按钮悬停 translateY 过渡 |
| 响应式 Flex | 电脑左侧导航，手机(≤480px)顶部汉堡菜单，无横向滚动 |
| JS 表单校验 | 注册/登录/新建书籍：手机号11位、密码≥6位、必填提示 |
| 数据由 JS 渲染（非写死） | 作品库、章节树、人物卡均由 fetch JSON 渲染 |
| 交互≥2项 | 搜索筛选、收藏⭐、夜间模式🌙、tab切换、章节展开收起（共5项） |
| localStorage 保存 | 夜间模式偏好、编辑器草稿兜底 |
| fetch 读数据 + 加载中/失败提示 | 作品库 fetch 转圈、失败可重试 |

### 加分项（共 +10）
- ✅ **对接 Flask 后端增删改查（+4）**：书籍/章节/人物卡/故事线全套 CRUD
- ✅ **ECharts 数据可视化（+2）**：近7天码字柱状图 + 累计折线图
- ✅ **无障碍设计（+2）**：表单 label 与 input 一一对应、键盘 Tab 可走主流程、focus-visible 样式
- ✅ **部署上线（+2）**：见部署章节（可选）

---

## 四、目录结构
```
xiaxie/
├── app.py            # Flask 主程序 + 全部接口
├── models.py         # 7 张数据表
├── requirements.txt
├── static/css/style.css   # 公共样式（芒果主题 + 响应式 + 夜间模式）
├── static/js/app.js       # 公共脚本（导航/夜间模式/fetch封装）
├── templates/        # 7 个页面 + _nav.html
├── instance/xiaxie.db     # SQLite 数据库（自动生成）
└── README.md
```

## 五、部署（加分项）
本地验证无误后，可任选其一：
- **Render / Railway / PythonAnywhere**：上传代码，设 `python app.py`，给公网网址。
- 注意：SQLite 需保留数据文件，免费平台选持久化磁盘。
