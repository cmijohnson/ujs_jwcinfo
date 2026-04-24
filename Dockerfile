FROM python:3.12-slim

WORKDIR /app

# 国内镜像加速
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 首次抓取生成 feed
RUN python run.py -c config.yaml || true

EXPOSE 8000

# 定时抓取 + 提供 HTTP 服务
CMD ["python", "run.py", "-c", "config.yaml", "--loop", "600", "--serve"]
