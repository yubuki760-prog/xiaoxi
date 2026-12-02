# ==================== 启动扫描器 ====================
import os
import json
import time
from datetime import datetime, timedelta
from .config import KNOWLEDGE_BASE_DIR, TASK_TRACKING_DIR, LOGS_DIR

class StartupScanner:
    """
    启动扫描器
    启动时扫描所有相关文件，进行查漏补错学习
    分析日志、失败记录、对话历史等
    """
    
    def __init__(self, log_callback=None, knowledge_manager=None, 
                 learning_engine=None, permanent_memory=None):
        self.log_callback = log_callback
        self.knowledge_manager = knowledge_manager
        self.learning_engine = learning_engine
        self.permanent_memory = permanent_memory
        
        self.scan_report_file = os.path.join(LOGS_DIR, "self_check.log")
        
        os.makedirs(LOGS_DIR, exist_ok=True)
        
        self._log("✅ 启动扫描器已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def full_startup_scan(self, learning_time_minutes=15):
        """
        完整启动扫描
        包括所有检查和学习项目
        """
        self._log("🚀 开始启动扫描...")
        
        start_time = datetime.now()
        scan_results = {
            "start_time": start_time.isoformat(),
            "end_time": None,
            "duration_minutes": 0,
            "scans_performed": [],
            "issues_found": [],
            "learning_triggered": [],
            "recommendations": []
        }
        
        # 1. 扫描永久规则
        self._log("📋 扫描永久规则...")
        rule_scan = self._scan_permanent_rules()
        scan_results["scans_performed"].append({
            "type": "permanent_rules",
            "result": rule_scan
        })
        
        # 2. 扫描知识库
        self._log("📚 扫描知识库...")
        knowledge_scan = self._scan_knowledge_base()
        scan_results["scans_performed"].append({
            "type": "knowledge_base",
            "result": knowledge_scan
        })
        
        # 3. 扫描学习日志
        self._log("📖 扫描学习日志...")
        learning_scan = self._scan_learning_logs()
        scan_results["scans_performed"].append({
            "type": "learning_logs",
            "result": learning_scan
        })
        
        # 4. 扫描操作日志
        self._log("⚙️ 扫描操作日志...")
        operation_scan = self._scan_operation_logs()
        scan_results["scans_performed"].append({
            "type": "operation_logs",
            "result": operation_scan
        })
        
        # 5. 扫描失败记录
        self._log("❌ 扫描失败记录...")
        failure_scan = self._scan_failure_records()
        scan_results["scans_performed"].append({
            "type": "failure_records",
            "result": failure_scan
        })
        
        # 6. 扫描对话历史
        self._log("💬 扫描对话历史...")
        conversation_scan = self._scan_conversation_history()
        scan_results["scans_performed"].append({
            "type": "conversation_history",
            "result": conversation_scan
        })
        
        # 7. 扫描插件状态
        self._log("🔌 扫描插件状态...")
        plugin_scan = self._scan_plugin_status()
        scan_results["scans_performed"].append({
            "type": "plugin_status",
            "result": plugin_scan
        })
        
        # 8. 扫描备份状态
        self._log("💾 扫描备份状态...")
        backup_scan = self._scan_backup_status()
        scan_results["scans_performed"].append({
            "type": "backup_status",
            "result": backup_scan
        })
        
        # 9. 执行启动学习（如果时间允许）
        if learning_time_minutes > 0:
            self._log(f"📖 执行启动学习（{learning_time_minutes}分钟）...")
            learning_result = self._execute_startup_learning(learning_time_minutes)
            scan_results["learning_triggered"].append(learning_result)
        
        # 10. 生成建议
        scan_results["recommendations"] = self._generate_recommendations(scan_results)
        
        # 完成扫描
        end_time = datetime.now()
        scan_results["end_time"] = end_time.isoformat()
        scan_results["duration_minutes"] = (end_time - start_time).total_seconds() / 60
        
        # 保存扫描报告
        self._save_scan_report(scan_results)
        
        self._log(f"✅ 启动扫描完成，耗时 {scan_results['duration_minutes']:.1f} 分钟")
        
        return scan_results
    
    def _scan_permanent_rules(self):
        """扫描永久规则"""
        if not self.permanent_memory:
            return {"status": "skipped", "reason": "永久记忆模块未初始化"}
        
        stats = self.permanent_memory.get_statistics()
        validation = self.permanent_memory.validate_rules()
        
        return {
            "status": "completed",
            "total_rules": stats.get("total_rules", 0),
            "by_category": stats.get("by_category", {}),
            "invalid_rules": validation.get("invalid", 0),
            "suggestions": self.permanent_memory.suggest_rule_improvements()
        }
    
    def _scan_knowledge_base(self):
        """扫描知识库"""
        if not self.knowledge_manager:
            return {"status": "skipped", "reason": "知识管理器未初始化"}
        
        stats = self.knowledge_manager.get_statistics()
        pending = self.knowledge_manager.get_pending_verification()
        
        # 应用时间衰减
        self.knowledge_manager.apply_time_decay()
        
        return {
            "status": "completed",
            "total_knowledge": stats.get("total", 0),
            "verified_knowledge": stats.get("verified", 0),
            "avg_confidence": stats.get("avg_confidence", 0),
            "pending_verification": len(pending),
            "by_topic": stats.get("by_topic", {})
        }
    
    def _scan_learning_logs(self):
        """扫描学习日志"""
        learning_log_file = os.path.join(TASK_TRACKING_DIR, "learning_logs", "learning_history.json")
        
        if not os.path.exists(learning_log_file):
            return {"status": "no_logs", "message": "没有学习日志"}
        
        try:
            with open(learning_log_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            logs = data.get("logs", [])
            
            # 分析学习成功率
            total = len(logs)
            success = sum(1 for l in logs if l.get("success"))
            avg_time = sum(l.get("time_spent_minutes", 0) for l in logs) / total if total > 0 else 0
            
            # 找出失败率高的学习方法
            method_stats = {}
            for log in logs:
                method = log.get("method_name", "unknown")
                if method not in method_stats:
                    method_stats[method] = {"success": 0, "fail": 0}
                if log.get("success"):
                    method_stats[method]["success"] += 1
                else:
                    method_stats[method]["fail"] += 1
            
            return {
                "status": "completed",
                "total_sessions": total,
                "success_rate": success / total if total > 0 else 0,
                "avg_time_minutes": avg_time,
                "method_performance": method_stats
            }
            
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _scan_operation_logs(self):
        """扫描操作日志"""
        # 查找操作日志文件
        log_files = []
        if os.path.exists(LOGS_DIR):
            for f in os.listdir(LOGS_DIR):
                if f.startswith("ai_actions_") and f.endswith(".log"):
                    log_files.append(os.path.join(LOGS_DIR, f))
        
        if not log_files:
            return {"status": "no_logs", "message": "没有操作日志"}
        # 继续扫描操作日志内容
        total_operations = 0
        success_count = 0
        error_types = {}
        
        for log_file in log_files[:5]:  # 只分析最近 5 个日志文件
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        total_operations += 1
                        if '成功' in line or 'Success' in line:
                            success_count += 1
                        if '错误' in line or 'Error' in line:
                            # 提取错误类型
                            for error_type in ['文件', '网络', '权限', '语法']:
                                if error_type in line:
                                    error_types[error_type] = error_types.get(error_type, 0) + 1
            except:
                continue
        
        return {
            "status": "completed",
            "total_operations": total_operations,
            "success_rate": success_count / total_operations if total_operations > 0 else 0,
            "common_errors": error_types
        }
    
    def _scan_failure_records(self):
        """扫描失败记录"""
        failure_file = os.path.join(KNOWLEDGE_BASE_DIR, "failures.db")
        
        if not os.path.exists(failure_file):
            return {"status": "no_records", "message": "没有失败记录（正常）"}
        
        try:
            import sqlite3
            conn = sqlite3.connect(failure_file)
            cursor = conn.cursor()
            
            # 检查表是否存在
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='failures'
            """)
            if not cursor.fetchone():
                conn.close()
                return {"status": "no_records", "message": "失败记录表不存在（正常）"}
            
            cursor.execute('SELECT COUNT(*) FROM failures')
            total = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM failures WHERE is_verified = 0')
            unverified = cursor.fetchone()[0]
            
            cursor.execute('''
                SELECT error_reason, COUNT(*) 
                FROM failures 
                GROUP BY error_reason 
                ORDER BY COUNT(*) DESC 
                LIMIT 5
            ''')
            top_errors = dict(cursor.fetchall())
            
            conn.close()
            
            return {
                "status": "completed",
                "total_failures": total,
                "unverified": unverified,
                "top_errors": top_errors,
                "needs_learning": unverified > 0
            }
            
        except Exception as e:
            return {"status": "error", "error": str(e), "message": "扫描失败记录出错"}


    
    def _scan_conversation_history(self):
        """扫描对话历史，提取新规则"""
        conversation_dir = KNOWLEDGE_BASE_DIR
        
        if not os.path.exists(conversation_dir):
            return {"status": "no_records", "message": "没有对话历史"}
        
        new_rules_found = 0
        files_scanned = 0
        
        for filename in os.listdir(conversation_dir):
            if filename.startswith('conversation_') and filename.endswith('.json'):
                files_scanned += 1
                filepath = os.path.join(conversation_dir, filename)
                
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    messages = data.get('messages', [])
                    for msg in messages:
                        if msg.get('role') == 'user':
                            content = msg.get('content', '')
                            # 检查是否包含规则性内容
                            if self.permanent_memory:
                                rules = self.permanent_memory.identify_rules_from_text(content)
                                new_rules_found += len(rules)
                
                except:
                    continue
        
        return {
            "status": "completed",
            "files_scanned": files_scanned,
            "potential_rules_found": new_rules_found
        }
    
    def _scan_plugin_status(self):
        """扫描插件状态"""
        from .plugin_auto_loader import PluginAutoLoader
        
        try:
            loader = PluginAutoLoader(self.log_callback)
            stats = loader.get_statistics()
            
            return {
                "status": "completed",
                "total_plugins": stats.get("total_plugins", 0),
                "active_plugins": stats.get("active_plugins", 0),
                "total_errors": stats.get("total_errors", 0),
                "auto_fixed": stats.get("auto_fixed", 0)
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _scan_backup_status(self):
        """扫描备份状态"""
        from .file_backup import FileBackupManager
        
        try:
            backup_mgr = FileBackupManager(self.log_callback)
            stats = backup_mgr.get_statistics()
            storage = backup_mgr.get_storage_usage()
            
            return {
                "status": "completed",
                "total_backups": stats.get("total_backups", 0),
                "expired": stats.get("expired", 0),
                "storage_mb": storage.get("total_size_mb", 0)
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _execute_startup_learning(self, time_budget_minutes):
        """执行启动学习"""
        start_time = time.time()
        learning_results = {
            "topics_learned": [],
            "time_spent_minutes": 0,
            "success": False
        }
        
        # 1. 验证待验证的知识
        if self.knowledge_manager:
            pending = self.knowledge_manager.get_pending_verification()
            for knowledge in pending[:5]:  # 最多验证 5 条
                if (time.time() - start_time) / 60 >= time_budget_minutes:
                    break
                
                result = self.knowledge_manager.verify_knowledge(knowledge["id"])
                learning_results["topics_learned"].append({
                    "topic": knowledge["topic"],
                    "verified": result.get("success", False)
                })
        
        # 2. 学习失败记录中的知识缺口
        if self.learning_engine:
            # 这里可以触发对失败记录的学习
            pass
        
        learning_results["time_spent_minutes"] = (time.time() - start_time) / 60
        learning_results["success"] = True
        
        return learning_results
    
    def _generate_recommendations(self, scan_results):
        """根据扫描结果生成建议"""
        recommendations = []
        
        # 检查知识库验证
        for scan in scan_results["scans_performed"]:
            if scan["type"] == "knowledge_base":
                result = scan["result"]
                if result.get("pending_verification", 0) > 10:
                    recommendations.append({
                        "priority": "high",
                        "type": "knowledge_verification",
                        "message": f"有 {result['pending_verification']} 条知识待验证，建议安排时间验证"
                    })
            
            if scan["type"] == "failure_records":
                result = scan["result"]
                if result.get("needs_learning"):
                    recommendations.append({
                        "priority": "high",
                        "type": "failure_learning",
                        "message": "有未验证的失败记录，建议触发学习"
                    })
            
            if scan["type"] == "plugin_status":
                result = scan["result"]
                if result.get("total_errors", 0) > 0:
                    recommendations.append({
                        "priority": "medium",
                        "type": "plugin_errors",
                        "message": f"发现 {result['total_errors']} 个插件错误，建议检查"
                    })
            
            if scan["type"] == "backup_status":
                result = scan["result"]
                if result.get("expired", 0) > 5:
                    recommendations.append({
                        "priority": "low",
                        "type": "backup_cleanup",
                        "message": f"有 {result['expired']} 个过期备份，建议清理"
                    })
        
        return recommendations
    
    def _save_scan_report(self, scan_results):
        """保存扫描报告"""
        with open(self.scan_report_file, 'w', encoding='utf-8') as f:
            json.dump(scan_results, f, indent=2, ensure_ascii=False)
        
        self._log(f"📄 扫描报告已保存：{self.scan_report_file}")
    
    def get_scan_summary(self):
        """获取最近一次扫描的摘要"""
        if not os.path.exists(self.scan_report_file):
            return {"status": "no_report", "message": "没有扫描报告"}
        
        try:
            with open(self.scan_report_file, 'r', encoding='utf-8') as f:
                report = json.load(f)
            
            return {
                "status": "success",
                "last_scan": report.get("end_time"),
                "duration_minutes": report.get("duration_minutes", 0),
                "scans_count": len(report.get("scans_performed", [])),
                "recommendations_count": len(report.get("recommendations", []))
            }
        except:
            return {"status": "error", "message": "读取报告失败"}
    
    def quick_scan(self):
        """快速扫描（只检查关键项目）"""
        self._log("⚡ 执行快速扫描...")
        
        results = {
            "status": "completed",
            "checks": []
        }
        
        # 1. 检查知识库
        if self.knowledge_manager:
            stats = self.knowledge_manager.get_statistics()
            results["checks"].append({
                "item": "knowledge_base",
                "status": "ok" if stats.get("total", 0) > 0 else "empty"
            })
        
        # 2. 检查永久规则
        if self.permanent_memory:
            stats = self.permanent_memory.get_statistics()
            results["checks"].append({
                "item": "permanent_rules",
                "status": "ok" if stats.get("total_rules", 0) > 0 else "empty"
            })
        
        # 3. 检查插件
        try:
            from .plugin_auto_loader import PluginAutoLoader
            loader = PluginAutoLoader(self.log_callback)
            stats = loader.get_statistics()
            results["checks"].append({
                "item": "plugins",
                "status": "ok" if stats.get("total_errors", 0) == 0 else "errors"
            })
        except:
            results["checks"].append({
                "item": "plugins",
                "status": "unknown"
            })
        
        self._log(f"✅ 快速扫描完成")
        return results
    
    def apply_recommendations(self, recommendations):
        """自动应用建议"""
        applied = 0
        
        for rec in recommendations:
            if rec["priority"] == "low" and rec["type"] == "backup_cleanup":
                # 自动清理过期备份
                from .file_backup import FileBackupManager
                backup_mgr = FileBackupManager(self.log_callback)
                result = backup_mgr.cleanup_expired_backups()
                if result.get("success"):
                    applied += 1
            
            elif rec["priority"] == "high" and rec["type"] == "knowledge_verification":
                # 触发知识验证
                if self.knowledge_manager:
                    pending = self.knowledge_manager.get_pending_verification()
                    for k in pending[:3]:
                        self.knowledge_manager.verify_knowledge(k["id"])
                    applied += 1
        
        self._log(f"✅ 自动应用了 {applied} 条建议")
        return {"success": True, "applied": applied}
