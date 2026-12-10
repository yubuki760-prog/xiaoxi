# ==================== 时间服务模块 ====================
import os
import json
from datetime import datetime
import requests
from .config import KNOWLEDGE_BASE_DIR

class TimeService:
    """时间服务 - 每次调用都获取最新北京时间"""
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.cache = None
        self.cache_timeout = 30
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def get_beijing_time(self):
        """获取北京时间（优先网络， fallback 本地）"""
        # 检查缓存
        if self.cache:
            cache_time, cache_result = self.cache
            if (datetime.now().timestamp() - cache_time) < self.cache_timeout:
                return cache_result
        
        # 尝试网络时间
        time_str = self._get_network_time()
        
        # 失败则用本地时间
        if not time_str:
            time_str = datetime.now().strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
        
        # 缓存结果
        self.cache = (datetime.now().timestamp(), time_str)
        return time_str
    
    def _get_network_time(self):
        """获取网络时间"""
        apis = [
            ("淘宝", "http://api.m.taobao.com/gw/api.md.time.query.json"),
            ("WorldTime", "https://worldtimeapi.org/api/timezone/Asia/Shanghai"),
            ("百度", "https://www.baidu.com"),
        ]
        
        for name, url in apis:
            try:
                resp = requests.get(url, timeout=3, headers={'User-Agent': 'Mozilla/5.0'})
                if resp.status_code == 200:
                    if "taobao" in url:
                        data = resp.json()
                        ts = data.get('data', {}).get('time', '')
                        if ts:
                            dt = datetime.fromtimestamp(int(ts) / 1000)
                            return dt.strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
                    elif "worldtimeapi" in url:
                        data = resp.json()
                        dt_str = data.get('datetime', '')
                        if dt_str:
                            return dt_str.replace('T', ' ').split('+')[0]
                    elif "baidu" in url:
                        date_header = resp.headers.get('Date', '')
                        if date_header:
                            dt = datetime.strptime(date_header, "%a, %d %b %Y %H:%M:%S GMT")
                            from datetime import timedelta
                            dt = dt + timedelta(hours=8)
                            return dt.strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
            except:
                continue
        return None
    
    def get_timestamp(self):
        """获取时间戳"""
        return datetime.now().timestamp()
