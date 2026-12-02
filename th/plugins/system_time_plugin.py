# ==================== 系统时间插件 ====================
import sys
import os
from datetime import datetime
import requests

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class SystemTimePlugin(Plugin):
    """
    系统时间插件
    用于查询本地系统时间和网络北京时间
    每次调用都会实时获取，确保时间准确性
    """
    name = "系统时间"
    description = "查询本地系统时间和网络北京时间"
    version = "1.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
        self.time_cache = None
        self.cache_timeout = 60  # 缓存 60 秒
    
    def get_capabilities(self):
        return [
            {"action": "get_local_time", "description": "获取本地系统时间"},
            {"action": "get_network_time", "description": "获取网络北京时间"},
            {"action": "get_timestamp", "description": "获取时间戳"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "get_local_time":
                return self._get_local_time()
            elif action == "get_network_time":
                return self._get_network_time()
            elif action == "get_timestamp":
                return self._get_timestamp()
            else:
                return {"success": False, "message": f"未知动作：{action}"}
        except Exception as e:
            self._log(f"❌ 时间查询失败：{e}")
            return {"success": False, "message": f"执行失败：{e}"}
    
    def _get_local_time(self):
        """获取本地系统时间"""
        current_time = datetime.now()
        time_str = current_time.strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][current_time.weekday()]
        
        result = {
            "success": True,
            "time": time_str,
            "weekday": weekday,
            "timestamp": current_time.timestamp(),
            "source": "本地系统时钟",
            "datetime_obj": current_time
        }
        self._log(f"🕐 本地时间：{time_str}")
        return result
    
    def _get_network_time(self):
        """获取网络北京时间（优先使用）"""
        # 检查缓存
        if self.time_cache:
            cache_time, cache_result = self.time_cache
            if (datetime.now().timestamp() - cache_time) < self.cache_timeout:
                self._log("🕐 使用缓存的网络时间")
                return cache_result
        
        # API 列表（按优先级）
        api_sources = [
            {
                "name": "淘宝时间 API",
                "url": "http://api.m.taobao.com/gw/api.md.time.query.json",
                "timeout": 5
            },
            {
                "name": "WorldTimeAPI",
                "url": "https://worldtimeapi.org/api/timezone/Asia/Shanghai",
                "timeout": 5
            },
            {
                "name": "国家授时中心",
                "url": "http://www.ntsc.ac.cn/",
                "timeout": 10
            },
            {
                "name": "百度时间 API",
                "url": "https://www.baidu.com",
                "timeout": 5
            }
        ]
        
        for api in api_sources:
            try:
                self._log(f"🌐 尝试获取时间：{api['name']}")
                resp = requests.get(api["url"], timeout=api["timeout"], headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                
                if resp.status_code == 200:
                    if "taobao" in api["url"]:
                        # 淘宝 API 解析
                        data = resp.json()
                        timestamp = data.get('data', {}).get('time', '')
                        if timestamp:
                            dt = datetime.fromtimestamp(int(timestamp) / 1000)
                            result = self._format_time_result(dt, api["name"])
                            self.time_cache = (datetime.now().timestamp(), result)
                            return result
                    
                    elif "worldtimeapi" in api["url"]:
                        # WorldTimeAPI 解析
                        data = resp.json()
                        datetime_str = data.get('datetime', '')
                        if datetime_str:
                            dt = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
                            result = self._format_time_result(dt, api["name"])
                            self.time_cache = (datetime.now().timestamp(), result)
                            return result
                    
                    elif "baidu" in api["url"]:
                        # 百度返回 Date 头
                        date_header = resp.headers.get('Date', '')
                        if date_header:
                            dt = datetime.strptime(date_header, "%a, %d %b %Y %H:%M:%S GMT")
                            from datetime import timedelta
                            dt = dt + timedelta(hours=8)  # 转换为北京时间
                            result = self._format_time_result(dt, api["name"])
                            self.time_cache = (datetime.now().timestamp(), result)
                            return result
            
            except Exception as e:
                self._log(f"⚠️ {api['name']} 获取失败：{e}")
                continue
        
        # 所有 API 都失败，返回本地时间
        self._log("⚠️ 网络时间获取失败，使用本地时间")
        return self._get_local_time()
    
    def _format_time_result(self, dt, source):
        """格式化时间结果"""
        time_str = dt.strftime("%Y 年%m 月%d 日 %H 时%M 分%S 秒")
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][dt.weekday()]
        
        return {
            "success": True,
            "time": time_str,
            "weekday": weekday,
            "timestamp": dt.timestamp(),
            "source": source,
            "datetime_obj": dt
        }
    
    def _get_timestamp(self):
        """获取当前时间戳"""
        return {
            "success": True,
            "timestamp": datetime.now().timestamp(),
            "source": "本地系统"
        }
    
    def clear_cache(self):
        """清除时间缓存"""
        self.time_cache = None
        self._log("🗑️ 时间缓存已清除")
