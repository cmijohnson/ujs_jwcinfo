# any2rss

把任意网站变成 RSS 订阅源。

## 特性

- YAML 配置，CSS 选择器提取内容，无需写代码
- 自动生成 RSS 2.0 XML
- 内置变更检测，只在有新内容时更新 feed
- 轻量 HTTP 服务器，直接供 RSS 阅读器订阅
- 支持代理、自定义 Header、请求间隔控制
- 仅依赖 requests + BeautifulSoup + feedgen，服务器部署简单

## 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/yourname/any2rss.git
cd any2rss

# 2. 安装依赖
pip install -r requirements.txt

# 3. 复制并编辑配置
cp config.example.yaml config.yaml
# 用编辑器打开 config.yaml，添加你要抓取的网站

# 4. 运行（一次性抓取 + 启动 HTTP 服务）
python run.py -s
```

此时访问 `http://your-server:8000/` 即可看到生成的 feed 文件列表。

## 命令行用法

```bash
# 一次性抓取所有站点
python run.py -c config.yaml

# 每 5 分钟抓取一次，并启动 HTTP 服务
python run.py -c config.yaml --loop 300 --serve

# 指定端口 + 调试模式
python run.py -s -v
```

## 配置说明

参考 `config.example.yaml`：

```yaml
sites:
  - name: 站点名称           # 显示在 feed 标题中
    url: https://example.com # 目标网页地址
    selectors:
      item: "article.post"   # 每条内容的容器（CSS 选择器）
      title: "h2 a"          # 标题（选填，支持嵌套选择器）
      link: "a @href"        # 链接（用 @attr 提取属性值）
      content: ".summary"    # 内容摘要（选填）
      date: "time @datetime" # 发布时间（选填，支持 @attr）
```

### 选择器语法

| 写法 | 含义 |
|------|------|
| `"h2 a"` | 第一个匹配元素的文本内容 |
| `"a @href"` | 第一个匹配元素的 href 属性 |
| `"img @src"` | 第一个匹配元素的 src 属性 |
| `".content @html"` | 匹配元素的 innerHTML（保留子标签） |
| `".content"` | 匹配元素的纯文本 |

### 全局配置

```yaml
server:
  host: 0.0.0.0     # HTTP 服务监听地址
  port: 8000        # HTTP 服务端口

feed:
  title: my feeds   # feed 前缀标题
  base_url: http://your-server:8000  # 生成的 feed 链接前缀

request:
  timeout: 15       # 请求超时（秒）
  delay: 2          # 两次请求间最小间隔（秒）
  proxy: http://127.0.0.1:7890  # 代理（可选）
```

## 部署建议

### 服务器后台运行

```bash
# 使用 nohup
nohup python run.py -c config.yaml --loop 600 --serve > any2rss.log 2>&1 &

# 或使用 systemd
```

### systemd 服务示例

```ini
[Unit]
Description=any2rss RSS Feed Generator
After=network.target

[Service]
Type=simple
WorkingDirectory=/path/to/any2rss
ExecStart=/usr/bin/python3 run.py -c config.yaml --loop 600 --serve
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
```

### Docker

```bash
docker build -t any2rss .
docker run -d -p 8000:8000 -v $(pwd)/config.yaml:/app/config.yaml any2rss
```

## 添加新站点

以 Hacker News 首页为例：

1. 打开目标网页，按 F12 打开开发者工具
2. 找到每条内容的**公共父元素**，确定其 CSS 选择器 → `item`
3. 在父元素内找到标题、链接、时间的元素 → 对应选择器
4. 填入 `config.yaml`：

```yaml
- name: Hacker News
  url: https://news.ycombinator.com/
  selectors:
    item: ".athing"
    title: ".titleline > a"
    link: ".titleline > a @href"
```

## License

MIT
