# MangoCraft Simple Voice Chat

MangoCraft 的 Simple Voice Chat 客户端补丁。使用 `.mangocraft.cn` 或 `.mgcraft.net` 的子域名进服时，语音优先连接 `sx2.server.mangocraft.cn:25565/UDP`。握手超时或语音连接掉线后，切换到 `je.server.mangocraft.cn:25565/UDP`。备用端口仍待实服确认。

## 自动同步

[GitHub Actions](https://github.com/Mangocraft-Org/mango-SVC/actions/workflows/sync.yml) 每天北京时间 10:23 检查 [Modrinth 上的 SVC Fabric 版本](https://modrinth.com/mod/simple-voice-chat/versions?l=fabric)，也支持手动运行。流程跟踪最新正式 Minecraft 版本对应的 SVC 正式版或 Beta，跳过 Minecraft 快照和 SVC Alpha。

新版本通过补丁应用和 `:fabric:build` 后，Actions 会更新 `upstream.json`。补丁冲突或构建失败时，文件保留上次验证成功的版本。上游源码按提交从 [Simple Voice Chat](https://github.com/henkelmax/simple-voice-chat) 获取，公开仓库存放 MangoCraft 的补丁和构建流程。

仓库连续 30 天无提交时，下一次成功检查会记录检查日期，维持公开仓库的定时工作流。

## 本地构建

安装 `upstream.json` 中 `java` 指定的 JDK，以及 Python 3、Git 和 curl。运行：

```sh
bash scripts/build.sh
```

生成的 JAR 位于 `dist/`。放入对应 Minecraft 版本的 Fabric 客户端 `mods` 目录，替换原有 Simple Voice Chat。
