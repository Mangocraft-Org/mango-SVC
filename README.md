# MangoCraft Simple Voice Chat

[玩家下载页](https://svc.mgcraft.net/) · [GitHub Releases](https://github.com/Mangocraft-Org/mango-SVC/releases) · [自动发布记录](https://github.com/Mangocraft-Org/mango-SVC/actions/workflows/sync.yml)

MangoCraft 的 Simple Voice Chat 客户端补丁。使用 `.mangocraft.cn` 或 `.mgcraft.net` 的子域名进服时，语音优先连接 `sx2.server.mangocraft.cn:25565/UDP`。握手超时或语音掉线时，切换到 `je.server.mangocraft.cn:25565/UDP`。备用端口仍待实服确认。

## 安装

为 Minecraft 1.21.11、26.1、26.2、26.3 或 26.4 选择对应的 Fabric JAR，放入客户端 `mods` 目录并替换原有 Simple Voice Chat。下载页会列出各 JAR 支持的具体版本。

## 自动同步与发布

GitHub Actions 每天北京时间 10:23 检查 [Modrinth 上的 SVC Fabric 版本](https://modrinth.com/mod/simple-voice-chat/versions?l=fabric)，也支持手动运行。流程分别跟踪 1.21.11、26.1、26.2、26.3 和 26.4 系列的正式版或 Beta，跳过快照和 Alpha。

通过补丁应用和 `:fabric:build` 后，每个新版 JAR 与 SHA-256 校验文件会发布到 Releases。下载页读取已发布的版本记录。某个系列构建失败时，该系列继续提供上次发布的 JAR。仓库连续 30 天无提交时，成功检查会记录日期，维持定时工作流。

## 本地构建

使用 JDK 25 运行构建，并安装 Python 3、Git 和 curl。构建 Minecraft 1.21.11 时还需安装 JDK 21 作为 Gradle 工具链。默认构建当前版本最高的系列，产物位于 `dist/`。

```sh
bash scripts/build.sh
```

构建指定系列时，可以传入单个版本记录。

```sh
jq '."26.1"' upstream.json > /tmp/mango-svc-26.1.json
bash scripts/build.sh /tmp/mango-svc-26.1.json
```

上游 Simple Voice Chat 由 [henkelmax](https://github.com/henkelmax/simple-voice-chat) 开发。
