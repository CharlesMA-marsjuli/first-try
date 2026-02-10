#!/usr/bin/env python3
import html
import secrets
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

DB_PATH = Path('data/app.db')


def ensure_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            '''CREATE TABLE IF NOT EXISTS raids (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                raid_time TEXT NOT NULL,
                timezone TEXT NOT NULL,
                description TEXT,
                required_tanks INTEGER NOT NULL DEFAULT 0,
                required_healers INTEGER NOT NULL DEFAULT 0,
                required_dps INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                manage_token TEXT NOT NULL UNIQUE
            )'''
        )
        conn.execute(
            '''CREATE TABLE IF NOT EXISTS registrations (
                id TEXT PRIMARY KEY,
                raid_id TEXT NOT NULL,
                character_name TEXT NOT NULL,
                player_class TEXT NOT NULL,
                role TEXT NOT NULL,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                FOREIGN KEY (raid_id) REFERENCES raids(id) ON DELETE CASCADE
            )'''
        )
        conn.commit()


def db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def page(title: str, body: str):
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 24px auto; padding: 0 16px; background: #0f172a; color: #e2e8f0; }}
    a {{ color: #7dd3fc; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
    input, textarea, select {{ width: 100%; margin: 6px 0 12px; padding: 10px; border: 1px solid #475569; border-radius: 6px; background: #0f172a; color: #e2e8f0; }}
    button {{ background: #0284c7; color: white; border: none; border-radius: 6px; padding: 10px 14px; cursor: pointer; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid #334155; text-align: left; padding: 8px; vertical-align: top; }}
    .row {{ display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }}
  </style>
</head>
<body>
{body}
</body>
</html>'''.encode()


class Handler(BaseHTTPRequestHandler):
    def send_html(self, status: int, content: bytes):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def redirect(self, location: str):
        self.send_response(302)
        self.send_header('Location', location)
        self.end_headers()

    def form_data(self):
        size = int(self.headers.get('Content-Length', '0'))
        raw = self.rfile.read(size).decode('utf-8')
        return {k: v[0] for k, v in parse_qs(raw).items()}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == '/':
            self.send_html(200, page('WoW Raid Planner', '''
            <h1>WoW Raid Planner</h1>
            <p>创建团本活动并分享给朋友报名（支持备注）。</p>
            <div class="card"><a href="/raids/new">创建新的 Raid 活动</a></div>
            '''))
            return

        if path == '/raids/new':
            self.send_html(200, page('创建活动', '''
            <h1>创建 Raid 活动</h1>
            <form method="post" action="/raids">
              <label>活动标题</label><input name="title" required maxlength="120" />
              <div class="row">
                <div><label>开始时间</label><input name="raid_time" type="datetime-local" required /></div>
                <div><label>时区描述</label><input name="timezone" value="Asia/Shanghai" required /></div>
              </div>
              <label>活动说明</label><textarea name="description" rows="4" maxlength="1000"></textarea>
              <div class="row">
                <div><label>需要坦克</label><input name="required_tanks" type="number" min="0" value="2" /></div>
                <div><label>需要治疗</label><input name="required_healers" type="number" min="0" value="4" /></div>
                <div><label>需要输出</label><input name="required_dps" type="number" min="0" value="14" /></div>
              </div>
              <button type="submit">创建并生成链接</button>
            </form>
            '''))
            return

        if path.startswith('/raids/') and path.count('/') == 2:
            raid_id = path.split('/')[-1]
            with db_conn() as conn:
                raid = conn.execute('SELECT * FROM raids WHERE id=?', (raid_id,)).fetchone()
                regs = conn.execute('SELECT * FROM registrations WHERE raid_id=? ORDER BY created_at DESC', (raid_id,)).fetchall()
            if not raid:
                self.send_html(404, page('Not found', '<h1>活动不存在</h1>'))
                return

            stat = {'tank': 0, 'healer': 0, 'dps': 0, 'flex': 0}
            for r in regs:
                stat[r['role']] = stat.get(r['role'], 0) + 1

            rows = ''.join(
                f"<tr><td>{html.escape(r['character_name'])}</td><td>{html.escape(r['player_class'])}</td><td>{html.escape(r['role'])}</td><td>{html.escape(r['notes'] or '')}</td><td>{html.escape(r['status'])}</td></tr>"
                for r in regs
            ) or '<tr><td colspan="5">暂无报名</td></tr>'

            body = f'''
            <h1>{html.escape(raid['title'])}</h1>
            <div class="card">
              <p><strong>时间：</strong>{html.escape(raid['raid_time'])} ({html.escape(raid['timezone'])})</p>
              <p><strong>说明：</strong>{html.escape(raid['description'] or '无')}</p>
              <p><strong>需求：</strong>坦克 {raid['required_tanks']} / 治疗 {raid['required_healers']} / 输出 {raid['required_dps']}</p>
              <p><strong>当前报名：</strong>坦克 {stat['tank']} / 治疗 {stat['healer']} / 输出 {stat['dps']} / 灵活 {stat['flex']}</p>
            </div>
            <div class="card">
              <h2>我要报名</h2>
              <form method="post" action="/raids/{quote(raid_id)}/register">
                <label>角色名</label><input name="character_name" required maxlength="64" />
                <label>职业/天赋</label><input name="player_class" required maxlength="64" />
                <label>意向职责</label>
                <select name="role"><option value="tank">tank</option><option value="healer">healer</option><option value="dps" selected>dps</option><option value="flex">flex</option></select>
                <label>备注</label><textarea name="notes" rows="3" maxlength="1000" placeholder="例如：可替补、迟到10分钟、优先某Boss"></textarea>
                <button type="submit">提交报名</button>
              </form>
            </div>
            <div class="card"><h2>报名列表</h2>
              <table><thead><tr><th>角色</th><th>职业</th><th>职责</th><th>备注</th><th>状态</th></tr></thead><tbody>{rows}</tbody></table>
            </div>
            '''
            self.send_html(200, page(raid['title'], body))
            return

        if path.startswith('/manage/'):
            raid_id = path.split('/')[-1]
            token = qs.get('token', [''])[0]
            with db_conn() as conn:
                raid = conn.execute('SELECT * FROM raids WHERE id=? AND manage_token=?', (raid_id, token)).fetchone()
                regs = conn.execute('SELECT * FROM registrations WHERE raid_id=? ORDER BY created_at DESC', (raid_id,)).fetchall() if raid else []
            if not raid:
                self.send_html(403, page('Forbidden', '<h1>管理链接无效</h1>'))
                return

            rows = ''
            for r in regs:
                rows += f'''
                <tr>
                  <td>{html.escape(r['character_name'])}</td>
                  <td>{html.escape(r['player_class'])}</td>
                  <td>{html.escape(r['role'])}</td>
                  <td>{html.escape(r['notes'] or '')}</td>
                  <td>
                    <form method="post" action="/manage/{quote(raid_id)}/status">
                      <input type="hidden" name="token" value="{html.escape(token)}" />
                      <input type="hidden" name="registration_id" value="{html.escape(r['id'])}" />
                      <select name="status">
                        <option {'selected' if r['status']=='pending' else ''}>pending</option>
                        <option {'selected' if r['status']=='accepted' else ''}>accepted</option>
                        <option {'selected' if r['status']=='waitlisted' else ''}>waitlisted</option>
                        <option {'selected' if r['status']=='declined' else ''}>declined</option>
                      </select>
                      <button type="submit">更新</button>
                    </form>
                  </td>
                </tr>
                '''

            body = f'''
            <h1>管理页：{html.escape(raid['title'])}</h1>
            <p><a href="/raids/{quote(raid_id)}">查看公开报名页</a></p>
            <div class="card"><table><thead><tr><th>角色</th><th>职业</th><th>职责</th><th>备注</th><th>状态</th></tr></thead><tbody>{rows or '<tr><td colspan="5">暂无报名</td></tr>'}</tbody></table></div>
            '''
            self.send_html(200, page('管理页', body))
            return

        self.send_html(404, page('Not found', '<h1>页面不存在</h1>'))

    def do_POST(self):
        path = urlparse(self.path).path

        if path == '/raids':
            data = self.form_data()
            title = (data.get('title') or '').strip()
            raid_time = (data.get('raid_time') or '').strip()
            timezone_text = (data.get('timezone') or '').strip()
            description = (data.get('description') or '').strip()
            if not title or not raid_time or not timezone_text:
                self.send_html(400, page('参数错误', '<h1>标题/时间/时区不能为空</h1>'))
                return

            raid_id = secrets.token_urlsafe(8)
            manage_token = secrets.token_urlsafe(16)
            with db_conn() as conn:
                conn.execute(
                    '''INSERT INTO raids (id,title,raid_time,timezone,description,required_tanks,required_healers,required_dps,created_at,manage_token)
                       VALUES (?,?,?,?,?,?,?,?,?,?)''',
                    (
                        raid_id,
                        title,
                        raid_time,
                        timezone_text,
                        description,
                        int(data.get('required_tanks', '0') or 0),
                        int(data.get('required_healers', '0') or 0),
                        int(data.get('required_dps', '0') or 0),
                        now_iso(),
                        manage_token,
                    ),
                )
                conn.commit()
            self.send_html(200, page('创建成功', f'''
                <h1>创建成功 ✅</h1>
                <div class="card"><p>公开报名链接：<a href="/raids/{raid_id}">/raids/{raid_id}</a></p>
                <p>管理链接（仅团长保存）：<a href="/manage/{raid_id}?token={manage_token}">/manage/{raid_id}?token={manage_token}</a></p></div>
            '''))
            return

        if path.startswith('/raids/') and path.endswith('/register'):
            raid_id = path.split('/')[2]
            data = self.form_data()
            character_name = (data.get('character_name') or '').strip()
            player_class = (data.get('player_class') or '').strip()
            role = (data.get('role') or 'dps').strip().lower()
            notes = (data.get('notes') or '').strip()
            if role not in {'tank', 'healer', 'dps', 'flex'}:
                role = 'dps'
            if not character_name or not player_class:
                self.send_html(400, page('参数错误', '<h1>角色名与职业不能为空</h1>'))
                return
            with db_conn() as conn:
                exists = conn.execute('SELECT id FROM raids WHERE id=?', (raid_id,)).fetchone()
                if not exists:
                    self.send_html(404, page('Not found', '<h1>活动不存在</h1>'))
                    return
                conn.execute(
                    '''INSERT INTO registrations (id,raid_id,character_name,player_class,role,notes,status,created_at)
                       VALUES (?,?,?,?,?,?,?,?)''',
                    (secrets.token_urlsafe(10), raid_id, character_name, player_class, role, notes, 'pending', now_iso()),
                )
                conn.commit()
            self.redirect(f'/raids/{quote(raid_id)}')
            return

        if path.startswith('/manage/') and path.endswith('/status'):
            raid_id = path.split('/')[2]
            data = self.form_data()
            token = (data.get('token') or '').strip()
            reg_id = (data.get('registration_id') or '').strip()
            status = (data.get('status') or 'pending').strip()
            if status not in {'pending', 'accepted', 'waitlisted', 'declined'}:
                status = 'pending'
            with db_conn() as conn:
                raid = conn.execute('SELECT id FROM raids WHERE id=? AND manage_token=?', (raid_id, token)).fetchone()
                if not raid:
                    self.send_html(403, page('Forbidden', '<h1>管理链接无效</h1>'))
                    return
                conn.execute('UPDATE registrations SET status=? WHERE id=? AND raid_id=?', (status, reg_id, raid_id))
                conn.commit()
            self.redirect(f'/manage/{quote(raid_id)}?token={quote(token)}')
            return

        self.send_html(404, page('Not found', '<h1>页面不存在</h1>'))


def run_server(host='0.0.0.0', port=8000):
    ensure_db()
    server = ThreadingHTTPServer((host, port), Handler)
    print(f'Server running at http://{host}:{port}')
    server.serve_forever()


if __name__ == '__main__':
    run_server()
