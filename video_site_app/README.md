# 简易视频网站示例

这个示例提供了：

- 用户注册 / 登录 / 退出
- 视频文件上传（本地存储）
- 首页视频列表播放

## 运行方式

```bash
pip install flask
python video_site_app/app.py
```

浏览器访问：`http://localhost:5001`

> 说明：默认使用 SQLite（`video_site_app/video_site.db`）保存用户和视频元数据，视频文件存到 `video_site_app/uploads/`。
