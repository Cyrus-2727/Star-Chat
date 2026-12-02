# 龙哥 Dragon Chat

[简体中文](#简体中文) · [English](#english)

<img src="public/static/img/dragon-chat-logo.jpg" alt="龙哥 Dragon Chat Logo" width="96" height="96">

## 简体中文

### 项目介绍

龙哥 Dragon Chat 是一款可在本地运行的网页聊天应用，基于 Flask、Flask-SocketIO 和 SQLite。用户可以在桌面或手机浏览器中添加好友、实时聊天和发送图片或视频。

### 功能列表

- **账号与个人资料**：注册、登录、修改昵称和上传头像。
- **好友管理**：按用户名或昵称搜索，发送、接受或拒绝好友请求，删除好友。
- **实时私聊**：发送文字、表情、图片和视频，查看聊天记录和最近一条消息的预览。
- **管理后台**：管理用户、账号状态、聊天和上传权限，并查看或删除消息。

### 安装与启动

需要 Git 和 Python 3.11（已验证）。可以在 VS Code 的终端执行以下命令。

1. 克隆仓库并进入项目目录。

   ```sh
   git clone https://github.com/Cyrus-2727/Star-Chat.git
   cd Star-Chat
   ```

2. 创建虚拟环境，安装依赖，然后从 `backend` 目录启动服务。

   **Windows PowerShell**

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Set-Location backend
   ..\.venv\Scripts\python.exe app.py
   ```

   **macOS / Linux**

   ```sh
   python3.11 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   cd backend
   ../.venv/bin/python app.py
   ```

3. 打开[登录页](http://127.0.0.1:9999/login)。保持终端运行，按 `Ctrl+C` 停止服务。如果 `9999` 端口已被占用，可修改 `backend/app.py` 中的端口，并在浏览器中使用对应端口。

从 `backend` 目录启动时，应用使用 `backend/chat.db` 存储账号和消息，上传的媒体保存在 `uploads/`。实时聊天页面通过 CDN 加载 Socket.IO 浏览器客户端。

数据库和上传文件只保存在本地，Git 会忽略它们。启动时会生成随机会话密钥。如需在重启后保留登录会话，请在环境变量 `DRAGON_CHAT_SECRET_KEY` 中提供自己生成的随机密钥。

### 使用说明

1. 打开[注册页](http://127.0.0.1:9999/register)，填写用户名、昵称和密码。已有账号可以直接打开[登录页](http://127.0.0.1:9999/login)。
2. 在聊天页选择 **添加好友**，搜索对方的用户名或昵称并发送请求。对方在 **好友请求** 中接受后，双方即可从 **好友** 列表打开对话。
3. 在输入框输入文字，点击 **发送**。使用表情按钮添加表情，或点击回形针选择图片或视频。
4. 想在同一台电脑测试双人聊天，可以用普通窗口和无痕窗口分别注册两个测试账号。

如需使用管理后台，先在 `backend` 目录中运行下面的命令，按提示设置至少 12 个字符的密码。命令可创建或重置 `admin` 账号，然后前往[管理员登录页](http://127.0.0.1:9999/admin/login)。

- Windows PowerShell · `..\.venv\Scripts\python.exe -m flask --app app set-admin-password`
- macOS / Linux · `../.venv/bin/python -m flask --app app set-admin-password`

## English

### Project overview

Dragon Chat is a web chat app you can run locally. It uses Flask, Flask-SocketIO, and SQLite. Users can add friends, chat in real time, and share images and videos from a desktop or mobile browser.

### Features

- **Accounts and profiles**: Register, sign in, change your display name, and upload an avatar.
- **Friends**: Search by username or display name, send, accept, or reject requests, and remove friends.
- **Real-time direct messages**: Send text, emoji, images, and videos. View chat history and previews of the latest message.
- **Admin dashboard**: Manage users, account status, and chat and upload permissions. View or delete messages.

### Installation and startup

Install Git and Python 3.11 (the tested version). You can run these commands in the VS Code terminal.

1. Clone the repository and enter the project folder.

   ```sh
   git clone https://github.com/Cyrus-2727/Star-Chat.git
   cd Star-Chat
   ```

2. Create a virtual environment, install the dependencies, and start the server from `backend`.

   **Windows PowerShell**

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Set-Location backend
   ..\.venv\Scripts\python.exe app.py
   ```

   **macOS / Linux**

   ```sh
   python3.11 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   cd backend
   ../.venv/bin/python app.py
   ```

3. Open the [login page](http://127.0.0.1:9999/login). Keep the terminal open while the server is running. Press `Ctrl+C` to stop it. If port `9999` is in use, change the port in `backend/app.py` and use the same port in your browser.

When you start the server from `backend`, the app stores accounts and messages in `backend/chat.db` and uploaded media in `uploads/`. The chat page loads the Socket.IO browser client from a CDN.

The database and uploads stay local and are ignored by Git. The app generates a random session key at startup. To keep sessions valid across restarts, set `DRAGON_CHAT_SECRET_KEY` to your own randomly generated secret in the environment.

### How to use

1. Open the [registration page](http://127.0.0.1:9999/register) and enter a username, display name, and password. If you already have an account, use the [login page](http://127.0.0.1:9999/login).
2. In the chat sidebar, select **添加好友** (Add Friends), search for the other user's username or display name, and send a request. After they accept it under **好友请求** (Friend Requests), either user can open the conversation from **好友** (Friends).
3. Enter a message and select **发送** (Send). Use the emoji button to insert an emoji or the paperclip to select an image or video.
4. To try a conversation on one computer, register two test accounts using a regular browser window and a private window.

To use the admin dashboard, run the matching command from `backend` and enter a password of at least 12 characters when prompted. This creates or resets the `admin` account. Then open the [admin login page](http://127.0.0.1:9999/admin/login).

- Windows PowerShell · `..\.venv\Scripts\python.exe -m flask --app app set-admin-password`
- macOS / Linux · `../.venv/bin/python -m flask --app app set-admin-password`

## Vercel 部署 / Deploy on Vercel

1. 在 Vercel 导入仓库，选择 **Flask**，根目录使用仓库根目录。\
   Import the repository in Vercel, choose **Flask**, and use the repository root.
2. 为项目连接一个新的 PostgreSQL 数据库，例如 Neon，并提供 `DATABASE_URL` 或 `POSTGRES_URL`。\
   Connect a new PostgreSQL database such as Neon. Set `DATABASE_URL` or `POSTGRES_URL`.
3. 在生产环境中设置至少 32 字符的随机 `DRAGON_CHAT_SECRET_KEY`。如需创建初始管理员，可先设置至少 12 字符的 `DRAGON_CHAT_ADMIN_PASSWORD`。管理员首次创建后可移除该变量。\
   Set a random `DRAGON_CHAT_SECRET_KEY` of at least 32 characters for production. To create the initial admin, optionally set `DRAGON_CHAT_ADMIN_PASSWORD` with at least 12 characters and remove it after the account is created.
4. 部署后打开登录页和注册页。数据库在首次请求时初始化。\
   Open the login and registration pages after deploying. The database initializes on the first request.

线上消息约每 4 秒自动刷新，附件与头像单文件上限为 4 MiB。线上数据库和本地 SQLite 数据库相互独立。\
Hosted conversations refresh about every four seconds. Each attachment or avatar may be up to 4 MiB. Hosted PostgreSQL and local SQLite data are stored separately.

## 许可证 / License

[MIT](LICENSE)
