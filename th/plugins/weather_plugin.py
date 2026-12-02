# ==================== 天气查询插件 ====================
import sys
import os
import requests

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from core.plugin_manager import Plugin

class WeatherPlugin(Plugin):
    name = "天气查询"
    description = "查询实时天气预报"
    version = "1.0.0"
    author = "筱溪助手"
    
    def __init__(self, log_callback=None):
        super().__init__(log_callback)
    
    def get_capabilities(self):
        return [
            {"action": "get_weather", "description": "查询天气预报"},
            {"action": "get_location", "description": "获取当前位置"},
        ]
    
    def execute(self, action, params):
        try:
            if action == "get_weather":
                return self._get_weather(params)
            elif action == "get_location":
                return self._get_location(params)
            else:
                return {"success": False, "message": f"未知动作：{action}"}
        except Exception as e:
            return {"success": False, "message": f"查询失败：{e}"}
    
    def _get_weather(self, params):
        city = params.get('city', 'Beijing')
        try:
            url = f"https://wttr.in/{city}?format=j1"
            resp = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
            data = resp.json()
            current = data['current_condition'][0]
            forecast = data['weather'][0]
            return {
                "success": True,
                "city": city,
                "temperature": f"{current.get('temp_C', 'N/A')}°C",
                "feels_like": f"{current.get('FeelsLikeC', 'N/A')}°C",
                "condition": current.get('weatherDesc', [{}])[0].get('value', 'N/A'),
                "humidity": f"{current.get('humidity', 'N/A')}%",
                "wind": f"{current.get('windspeedKmph', 'N/A')} km/h",
                "today_high": f"{forecast.get('maxtempC', 'N/A')}°C",
                "today_low": f"{forecast.get('mintempC', 'N/A')}°C",
            }
        except Exception as e:
            return {"success": False, "message": f"天气查询失败：{e}"}
    
    def _get_location(self, params):
        try:
            resp = requests.get("https://ipapi.co/json/", timeout=5)
            data = resp.json()
            return {
                "success": True,
                "city": data.get('city', '未知'),
                "region": data.get('region', '未知'),
                "country": data.get('country_name', '未知'),
            }
        except:
            return {"success": False, "message": "无法获取位置"}
