# ==================== 文件备份管理器 ====================
import os
import shutil
import json
import sqlite3
import hashlib
from datetime import datetime, timedelta
from .config import KNOWLEDGE_BASE_DIR

class FileBackupManager:
    """
    文件备份管理器
    管理核心文件的备份和恢复
    支持自动备份、手动备份、恢复、清理
    """
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.backups_dir = os.path.join(KNOWLEDGE_BASE_DIR, "backups")
        self.db_path = os.path.join(KNOWLEDGE_BASE_DIR, "backups.db")
        
        os.makedirs(self.backups_dir, exist_ok=True)
        
        self._init_database()
        self._log("✅ 文件备份管理器已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_database(self):
        """初始化备份数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS backup_records (
                id TEXT PRIMARY KEY,
                original_file TEXT NOT NULL,
                backup_file TEXT NOT NULL,
                backup_reason TEXT,
                file_hash TEXT,
                file_size INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                restored BOOLEAN DEFAULT 0,
                restored_at TIMESTAMP,
                expires_at TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_original ON backup_records(original_file)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_restored ON backup_records(restored)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_expires ON backup_records(expires_at)
        ''')
        
        conn.commit()
        conn.close()
    
    def create_backup(self, file_path, reason="manual", keep_days=30):
        """
        创建文件备份
        自动计算哈希值，记录备份信息
        """
        if not os.path.exists(file_path):
            return {"success": False, "message": "文件不存在"}
        
        # 生成备份 ID
        backup_id = hashlib.md5(
            f"{file_path}{datetime.now()}".encode()
        ).hexdigest()[:16]
        
        # 生成备份文件名
        filename = os.path.basename(file_path)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f"{filename}.{timestamp}.bak"
        backup_path = os.path.join(self.backups_dir, backup_filename)
        
        try:
            # 复制文件
            shutil.copy2(file_path, backup_path)
            
            # 计算哈希值
            file_hash = self._calculate_file_hash(file_path)
            file_size = os.path.getsize(file_path)
            
            # 计算过期时间
            expires_at = datetime.now() + timedelta(days=keep_days)
            
            # 记录到数据库
            self._record_backup(backup_id, file_path, backup_path, reason, 
                               file_hash, file_size, expires_at)
            
            self._log(f"💾 创建备份：{filename} → {backup_filename}")
            
            return {
                "success": True,
                "backup_id": backup_id,
                "backup_path": backup_path,
                "expires_at": expires_at.isoformat()
            }
            
        except Exception as e:
            self._log(f"❌ 创建备份失败：{e}")
            return {"success": False, "error": str(e)}
    
    def _record_backup(self, backup_id, original_file, backup_file, reason, 
                       file_hash, file_size, expires_at):
        """记录备份信息到数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO backup_records 
            (id, original_file, backup_file, backup_reason, file_hash, 
             file_size, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (backup_id, original_file, backup_file, reason, file_hash, 
              file_size, datetime.now().isoformat(), expires_at.isoformat()))
        
        conn.commit()
        conn.close()
    
    def _calculate_file_hash(self, filepath):
        """计算文件哈希值"""
        hasher = hashlib.md5()
        with open(filepath, 'rb') as f:
            buf = f.read()
            hasher.update(buf)
        return hasher.hexdigest()
    
    def restore_backup(self, backup_id, target_path=None):
        """
        恢复备份
        可以恢复到原位置或指定位置
        """
        backup_record = self._get_backup_record(backup_id)
        
        if not backup_record:
            return {"success": False, "message": "备份记录不存在"}
        
        backup_file = backup_record["backup_file"]
        
        if not os.path.exists(backup_file):
            return {"success": False, "message": "备份文件不存在"}
        
        # 确定恢复目标
        if target_path:
            restore_path = target_path
        else:
            restore_path = backup_record["original_file"]
        
        try:
            # 恢复文件
            shutil.copy2(backup_file, restore_path)
            
            # 更新数据库
            self._mark_restored(backup_id)
            
            self._log(f"🔄 恢复备份：{backup_id} → {restore_path}")
            
            return {
                "success": True,
                "restore_path": restore_path,
                "restored_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            self._log(f"❌ 恢复备份失败：{e}")
            return {"success": False, "error": str(e)}
    
    def _get_backup_record(self, backup_id):
        """获取备份记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM backup_records WHERE id = ?
        ''', (backup_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "id": row[0], "original_file": row[1], "backup_file": row[2],
                "backup_reason": row[3], "file_hash": row[4], "file_size": row[5],
                "created_at": row[6], "restored": row[7], "restored_at": row[8],
                "expires_at": row[9]
            }
        return None
    
    def _mark_restored(self, backup_id):
        """标记备份为已恢复"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE backup_records 
            SET restored = 1, restored_at = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), backup_id))
        
        conn.commit()
        conn.close()
    
    def list_backups(self, original_file=None, include_expired=False):
        """列出所有备份"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if original_file:
            cursor.execute('''
                SELECT * FROM backup_records 
                WHERE original_file = ?
                ORDER BY created_at DESC
            ''', (original_file,))
        elif include_expired:
            cursor.execute('''
                SELECT * FROM backup_records 
                ORDER BY created_at DESC
            ''')
        else:
            cursor.execute('''
                SELECT * FROM backup_records 
                WHERE expires_at > CURRENT_TIMESTAMP
                ORDER BY created_at DESC
            ''')
        
        backups = []
        for row in cursor.fetchall():
            backups.append({
                "id": row[0], "original_file": row[1], "backup_file": row[2],
                "backup_reason": row[3], "file_hash": row[4], "file_size": row[5],
                "created_at": row[6], "restored": row[7], "restored_at": row[8],
                "expires_at": row[9]
            })
        
        conn.close()
        return backups
    
    def get_backup_history(self, original_file):
        """获取文件的备份历史"""
        backups = self.list_backups(original_file)
        
        history = {
            "file": original_file,
            "total_backups": len(backups),
            "backups": backups
        }
        
        return history
    
    def delete_backup(self, backup_id):
        """删除备份"""
        backup_record = self._get_backup_record(backup_id)
        
        if not backup_record:
            return {"success": False, "message": "备份记录不存在"}
        
        backup_file = backup_record["backup_file"]
        
        try:
            # 删除备份文件
            if os.path.exists(backup_file):
                os.remove(backup_file)
            
            # 删除数据库记录
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                DELETE FROM backup_records WHERE id = ?
            ''', (backup_id,))
            
            conn.commit()
            conn.close()
            
            self._log(f"🗑️ 删除备份：{backup_id}")
            
            return {"success": True}
            
        except Exception as e:
            self._log(f"❌ 删除备份失败：{e}")
            return {"success": False, "error": str(e)}
    
    def cleanup_expired_backups(self):
        """清理过期的备份"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 查找过期备份
        cursor.execute('''
            SELECT id, backup_file FROM backup_records 
            WHERE expires_at < CURRENT_TIMESTAMP
        ''')
        
        expired = cursor.fetchall()
        
        deleted_count = 0
        for backup_id, backup_file in expired:
            # 删除文件
            if os.path.exists(backup_file):
                os.remove(backup_file)
            
            # 删除记录
            cursor.execute('''
                DELETE FROM backup_records WHERE id = ?
            ''', (backup_id,))
            
            deleted_count += 1
        
        conn.commit()
        conn.close()
        
        if deleted_count > 0:
            self._log(f"🧹 清理了 {deleted_count} 个过期备份")
        
        return {"success": True, "deleted": deleted_count}
    
    def verify_backup_integrity(self, backup_id):
        """验证备份文件完整性"""
        backup_record = self._get_backup_record(backup_id)
        
        if not backup_record:
            return {"success": False, "message": "备份记录不存在"}
        
        backup_file = backup_record["backup_file"]
        
        if not os.path.exists(backup_file):
            return {"success": False, "message": "备份文件不存在"}
        
        # 计算当前哈希
        current_hash = self._calculate_file_hash(backup_file)
        original_hash = backup_record["file_hash"]
        
        if current_hash == original_hash:
            return {"success": True, "integrity": "valid", "message": "备份文件完整"}
        else:
            return {
                "success": True, 
                "integrity": "corrupted",
                "message": "备份文件可能已损坏",
                "original_hash": original_hash,
                "current_hash": current_hash
            }
    
    def get_statistics(self):
        """获取备份统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 总备份数
        cursor.execute('SELECT COUNT(*) FROM backup_records')
        total = cursor.fetchone()[0]
        
        # 未恢复的备份数
        cursor.execute('SELECT COUNT(*) FROM backup_records WHERE restored = 0')
        not_restored = cursor.fetchone()[0]
        
        # 过期备份数
        cursor.execute('''
            SELECT COUNT(*) FROM backup_records 
            WHERE expires_at < CURRENT_TIMESTAMP
        ''')
        expired = cursor.fetchone()[0]
        
        # 总备份大小
        cursor.execute('SELECT SUM(file_size) FROM backup_records')
        total_size = cursor.fetchone()[0] or 0
        
        conn.close()
        
        return {
            "total_backups": total,
            "not_restored": not_restored,
            "expired": expired,
            "total_size_bytes": total_size,
            "total_size_mb": total_size / (1024 * 1024)
        }
    
    def backup_core_files(self, files_to_backup):
        """批量备份核心文件"""
        results = {
            "success": 0,
            "failed": 0,
            "details": []
        }
        
        for file_path in files_to_backup:
            if os.path.exists(file_path):
                result = self.create_backup(file_path, reason="core_file_auto")
                if result["success"]:
                    results["success"] += 1
                else:
                    results["failed"] += 1
                
                results["details"].append({
                    "file": file_path,
                    "result": result
                })
            else:
                results["failed"] += 1
                results["details"].append({
                    "file": file_path,
                    "result": {"success": False, "message": "文件不存在"}
                })
        
        self._log(f"📦 批量备份完成：成功 {results['success']}, 失败 {results['failed']}")
        
        return results
    def auto_backup_before_modify(self, file_path):
        """
        修改文件前自动备份
        在 AI 修改核心文件前调用
        """
        self._log(f"🔒 修改前自动备份：{file_path}")
        return self.create_backup(file_path, reason="before_modify", keep_days=90)
    
    def restore_if_modify_failed(self, backup_id, original_path):
        """
        如果修改失败则恢复备份
        用于核心文件修改后的回滚
        """
        self._log(f"🔄 修改失败，恢复备份：{backup_id}")
        return self.restore_backup(backup_id, original_path)
    
    def create_backup_schedule(self, files_to_backup, interval_hours=24):
        """
        创建定时备份计划
        定期备份重要文件
        """
        schedule = {
            "files": files_to_backup,
            "interval_hours": interval_hours,
            "last_backup": None,
            "next_backup": datetime.now() + timedelta(hours=interval_hours)
        }
        
        schedule_file = os.path.join(KNOWLEDGE_BASE_DIR, "backup_schedule.json")
        
        with open(schedule_file, 'w', encoding='utf-8') as f:
            json.dump(schedule, f, indent=2, ensure_ascii=False)
        
        self._log(f"⏰ 创建备份计划：每 {interval_hours} 小时")
        
        return {"success": True, "schedule": schedule}
    
    def check_and_execute_scheduled_backup(self):
        """检查并执行定时备份"""
        schedule_file = os.path.join(KNOWLEDGE_BASE_DIR, "backup_schedule.json")
        
        if not os.path.exists(schedule_file):
            return {"success": False, "message": "没有备份计划"}
        
        with open(schedule_file, 'r', encoding='utf-8') as f:
            schedule = json.load(f)
        
        next_backup = datetime.fromisoformat(schedule["next_backup"])
        
        if datetime.now() >= next_backup:
            # 执行备份
            results = self.backup_core_files(schedule["files"])
            
            # 更新计划
            schedule["last_backup"] = datetime.now().isoformat()
            schedule["next_backup"] = (
                datetime.now() + timedelta(hours=schedule["interval_hours"])
            ).isoformat()
            
            with open(schedule_file, 'w', encoding='utf-8') as f:
                json.dump(schedule, f, indent=2, ensure_ascii=False)
            
            self._log(f"✅ 定时备份已完成")
            
            return {"success": True, "results": results, "scheduled": True}
        else:
            return {
                "success": True,
                "scheduled": False,
                "next_backup": schedule["next_backup"]
            }
    
    def compare_file_versions(self, original_path, backup_id):
        """比较原文件和备份版本的差异"""
        backup_record = self._get_backup_record(backup_id)
        
        if not backup_record:
            return {"success": False, "message": "备份记录不存在"}
        
        if not os.path.exists(original_path):
            return {"success": False, "message": "原文件不存在"}
        
        backup_file = backup_record["backup_file"]
        
        # 计算哈希对比
        original_hash = self._calculate_file_hash(original_path)
        backup_hash = backup_record["file_hash"]
        
        if original_hash == backup_hash:
            return {
                "success": True,
                "changed": False,
                "message": "文件未发生变化"
            }
        else:
            # 读取内容对比（简单实现）
            with open(original_path, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            with open(backup_file, 'r', encoding='utf-8') as f:
                backup_content = f.read()
            
            original_lines = len(original_content.splitlines())
            backup_lines = len(backup_content.splitlines())
            
            return {
                "success": True,
                "changed": True,
                "original_hash": original_hash,
                "backup_hash": backup_hash,
                "original_lines": original_lines,
                "backup_lines": backup_lines,
                "size_diff": os.path.getsize(original_path) - backup_record["file_size"]
            }
    
    def merge_backup_with_current(self, backup_id, original_path):
        """
        合并备份版本与当前版本
        用于保留两者的修改
        """
        backup_record = self._get_backup_record(backup_id)
        
        if not backup_record:
            return {"success": False, "message": "备份记录不存在"}
        
        backup_file = backup_record["backup_file"]
        
        if not os.path.exists(backup_file) or not os.path.exists(original_path):
            return {"success": False, "message": "文件不存在"}
        
        # 读取两个版本
        with open(original_path, 'r', encoding='utf-8') as f:
            current_content = f.read()
        
        with open(backup_file, 'r', encoding='utf-8') as f:
            backup_content = f.read()
        
        # 简单合并（实际应该用更复杂的 diff 算法）
        merged_content = f"""# ==================== 合并版本 ====================
# 合并时间：{datetime.now().isoformat()}
# 原始版本：{backup_record['created_at']}
# 当前版本：{datetime.now().isoformat()}

# --- 备份版本内容 ---
{backup_content}

# --- 当前版本新增内容 ---
{current_content}
"""
        
        # 保存合并版本
        merge_path = f"{original_path}.merged"
        with open(merge_path, 'w', encoding='utf-8') as f:
            f.write(merged_content)
        
        self._log(f"🔀 合并版本已保存：{merge_path}")
        
        return {
            "success": True,
            "merge_path": merge_path
        }
    
    def export_backup_log(self, filepath):
        """导出备份日志"""
        backups = self.list_backups(include_expired=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(backups, f, indent=2, ensure_ascii=False)
        
        self._log(f"📤 导出备份日志：{filepath}")
        
        return {"success": True, "count": len(backups)}
    
    def import_backup_log(self, filepath):
        """导入备份日志"""
        if not os.path.exists(filepath):
            return {"success": False, "message": "文件不存在"}
        
        with open(filepath, 'r', encoding='utf-8') as f:
            backups = json.load(f)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        imported = 0
        for backup in backups:
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO backup_records 
                    (id, original_file, backup_file, backup_reason, file_hash,
                     file_size, created_at, restored, restored_at, expires_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    backup["id"], backup["original_file"], backup["backup_file"],
                    backup["backup_reason"], backup["file_hash"], backup["file_size"],
                    backup["created_at"], backup["restored"], backup["restored_at"],
                    backup["expires_at"]
                ))
                imported += 1
            except:
                continue
        
        conn.commit()
        conn.close()
        
        self._log(f"📥 导入 {imported} 条备份记录")
        
        return {"success": True, "imported": imported}
    
    def get_recent_backups(self, limit=10):
        """获取最近的备份"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM backup_records 
            ORDER BY created_at DESC 
            LIMIT ?
        ''', (limit,))
        
        backups = []
        for row in cursor.fetchall():
            backups.append({
                "id": row[0], "original_file": row[1], "backup_file": row[2],
                "backup_reason": row[3], "created_at": row[6], "restored": row[7]
            })
        
        conn.close()
        
        return backups
    
    def search_backups(self, keyword):
        """搜索备份"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM backup_records 
            WHERE original_file LIKE ? OR backup_reason LIKE ?
            ORDER BY created_at DESC
        ''', (f"%{keyword}%", f"%{keyword}%"))
        
        backups = []
        for row in cursor.fetchall():
            backups.append({
                "id": row[0], "original_file": row[1], "backup_file": row[2],
                "backup_reason": row[3], "created_at": row[6]
            })
        
        conn.close()
        
        return backups
    
    def get_backup_chain(self, original_file):
        """
        获取文件的完整备份链
        显示所有历史版本
        """
        backups = self.list_backups(original_file, include_expired=True)
        
        if not backups:
            return {"success": False, "message": "没有备份记录"}
        
        chain = {
            "file": original_file,
            "versions": [],
            "first_backup": backups[-1]["created_at"] if backups else None,
            "latest_backup": backups[0]["created_at"] if backups else None,
            "total_versions": len(backups)
        }
        
        for i, backup in enumerate(backups):
            chain["versions"].append({
                "version": i + 1,
                "backup_id": backup["id"],
                "created_at": backup["created_at"],
                "reason": backup["backup_reason"],
                "restored": backup["restored"],
                "file_size": backup["file_size"]
            })
        
        return chain
    
    def restore_to_version(self, original_file, version_number):
        """恢复到特定版本"""
        chain = self.get_backup_chain(original_file)
        
        if not chain["success"]:
            return chain
        
        if version_number < 1 or version_number > chain["total_versions"]:
            return {
                "success": False,
                "message": f"版本号超出范围 (1-{chain['total_versions']})"
            }
        
        # 版本列表是倒序的，需要反转
        target_backup = chain["versions"][chain["total_versions"] - version_number]
        
        return self.restore_backup(target_backup["backup_id"])
    
    def cleanup_old_backups(self, keep_count=5, keep_days=30):
        """
        清理旧备份
        每个文件保留最近 N 个备份，或删除超过 N 天的备份
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 获取所有不同的原文件
        cursor.execute('''
            SELECT DISTINCT original_file FROM backup_records
        ''')
        
        files = [row[0] for row in cursor.fetchall()]
        
        deleted_count = 0
        
        for original_file in files:
            # 获取该文件的所有备份
            cursor.execute('''
                SELECT id, backup_file, created_at FROM backup_records
                WHERE original_file = ?
                ORDER BY created_at DESC
            ''', (original_file,))
            
            backups = cursor.fetchall()
            
            # 保留最近的 keep_count 个
            for i, (backup_id, backup_file, created_at) in enumerate(backups):
                if i >= keep_count:
                    # 删除旧备份
                    if os.path.exists(backup_file):
                        os.remove(backup_file)
                    
                    cursor.execute('''
                        DELETE FROM backup_records WHERE id = ?
                    ''', (backup_id,))
                    
                    deleted_count += 1
        
        conn.commit()
        conn.close()
        
        # 清理过期备份
        self.cleanup_expired_backups()
        
        self._log(f"🧹 清理完成，删除 {deleted_count} 个旧备份")
        
        return {"success": True, "deleted": deleted_count}
    
    def verify_all_backups(self):
        """验证所有备份文件的完整性"""
        backups = self.list_backups(include_expired=True)
        
        results = {
            "total": len(backups),
            "valid": 0,
            "corrupted": 0,
            "missing": 0,
            "details": []
        }
        
        for backup in backups:
            verification = self.verify_backup_integrity(backup["id"])
            
            if not verification["success"]:
                results["missing"] += 1
                results["details"].append({
                    "backup_id": backup["id"],
                    "status": "missing"
                })
            elif verification["integrity"] == "valid":
                results["valid"] += 1
                results["details"].append({
                    "backup_id": backup["id"],
                    "status": "valid"
                })
            else:
                results["corrupted"] += 1
                results["details"].append({
                    "backup_id": backup["id"],
                    "status": "corrupted"
                })
        
        self._log(f"📊 备份验证完成：{results['valid']} 有效，{results['corrupted']} 损坏，{results['missing']} 丢失")
        
        return results
    
    def get_storage_usage(self):
        """获取备份存储空间使用情况"""
        total_size = 0
        backup_count = 0
        
        if os.path.exists(self.backups_dir):
            for root, dirs, files in os.walk(self.backups_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    if os.path.exists(file_path):
                        total_size += os.path.getsize(file_path)
                        backup_count += 1
        
        return {
            "total_backups": backup_count,
            "total_size_bytes": total_size,
            "total_size_mb": total_size / (1024 * 1024),
            "total_size_gb": total_size / (1024 * 1024 * 1024)
        }
