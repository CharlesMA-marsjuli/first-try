# WoW Raid Planner（可直接运行版）

这是一个可以直接运行并分享给朋友使用的网页应用：

- 访客可以创建 Raid 活动报名表
- 其他访客可以在公开链接报名并填写备注
- 团长可使用管理链接更新报名状态（pending/accepted/waitlisted/declined）

## 快速开始

> 无需安装第三方依赖，使用 Python 3 标准库即可运行。

```bash
python3 server.py
```

启动后访问：

- 首页：`http://localhost:8000/`
- 创建活动：`http://localhost:8000/raids/new`

## 使用流程

1. 打开 `/raids/new` 创建活动。
2. 创建成功后会返回两个链接：
   - 公开报名链接（发给朋友）
   - 管理链接（自己保存）
3. 朋友通过公开链接报名，可填写角色、职业、职责、备注。
4. 团长通过管理链接修改报名状态。

## 主要页面

- `/` 首页
- `/raids/new` 创建活动
- `/raids/:raidId` 公开报名页
- `/manage/:raidId?token=...` 管理页

## 数据存储

- 使用 SQLite，数据库文件：`data/app.db`

## 公开分享给朋友的方法

你可以把这个项目部署到任意支持 Python 的平台（如 Railway/Render/Fly.io），部署后把域名发给朋友即可。

本地临时分享可使用内网穿透工具（例如 cloudflared / ngrok），将 `localhost:8000` 暴露到公网。

## 运行测试

```bash
python3 -m unittest -v
```
