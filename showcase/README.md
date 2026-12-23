# PAOS website / 项目主页

From the repository root, export to a new directory and preview on loopback. / 在仓库根目录导出到全新目录，仅通过本机回环预览。

```sh
python -B showcase/export.py ../paos-preview
python -m http.server 8080 --bind 127.0.0.1 --directory ../paos-preview
```

Open / 打开 [English](http://127.0.0.1:8080/) · [中文](http://127.0.0.1:8080/zh.html). The [public site](https://paos-project.wenzaiyin.chatgpt.site/) uses only the export. Refresh it after review. / [公开站点](https://paos-project.wenzaiyin.chatgpt.site/zh.html)仅使用导出内容，评审后单独更新。

The silent 20-second montage uses the existing standalone, unified, local-disk and beta-stats PNGs in that order, five seconds each. The separate Lakeside film is a concept. / 无声演示依次展示既有的四张仿真截图，每张五秒。《湖畔》另列为概念片。
