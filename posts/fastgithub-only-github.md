---
title: 让只有 GitHub 走加速
date: 2026-12-02
tags: 网络, 工具, Linux
summary: 把 FastGithub 改成只接管 GitHub 域名，其余流量一律直连。记录代理层、PAC 和证书三处的改动。
---

FastGithub 的思路是本地起一个代理，把 GitHub 的域名解析到更快的 IP。但默认情况下，浏览器把**所有**流量都交给它，非 GitHub 的请求也要绕一圈。理想的状态是：只有 GitHub 走加速，其他域名原样直连。

这次改动的核心是一个开关：`OnlyProxyGithub`。

## 三层都要拦住

只改 PAC 是不够的，因为客户端可能直接连代理端口。

**第一层，PAC。** 白名单之外的域名、私有地址、环回地址全部返回 `DIRECT`：

```js
if (isGithubDomain(host)) return "PROXY 127.0.0.1:38457";
return "DIRECT";
```

**第二层，CONNECT 隧道。** 解析 `CONNECT host:443` 里的域名，非 GitHub 的直接用系统 DNS 解析并原生 `Socket.ConnectAsync`，不经过加速解析，也不做 TLS 中间人。

**第三层，明文 HTTP。** 反向代理时用 `SocketsHttpHandler { UseProxy = false }` 转发，避免请求再次回到自己。

## 证书这件事

GitHub 走 TLS 中间人，就必须信任 FastGithub 的自签 CA。Linux 上装进系统信任库只解决了一半问题——Firefox（尤其是 snap 版）用的是自己的 NSS 库，要单独导入：

```bash
certutil -A -n "FastGithub CA" -t "C,," \
  -i cacert/fastgithub.crt \
  -d "sql:$HOME/snap/firefox/common/.mozilla/firefox/<profile>"
```

Chrome / Chromium 则看 `~/.pki/nssdb`。

## 开机自启

最后交给 systemd，用普通用户运行，启动前把最新证书同步到系统信任库：

```ini
[Service]
User=mcxiaoyang
WorkingDirectory=/path/to/fastgithub
ExecStartPre=+/usr/bin/install -m 0644 cacert/fastgithub.crt /usr/local/share/ca-certificates/fastgithub.crt
ExecStartPre=+/usr/sbin/update-ca-certificates
ExecStart=/path/to/fastgithub
Restart=on-failure
```

验证结果：`https://github.com` 的响应头里出现 `server: FastGithub`，`https://example.com` 的证书是它自己的，PAC 里没有任何非 GitHub 的 `PROXY` 条目。

有时候，“加速”的反面不是变快，而是**不打扰**。
