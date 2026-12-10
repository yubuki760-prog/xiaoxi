# ==================== 永久记忆模块 ====================
import os
import sqlite3
import json
import hashlib
import re
from datetime import datetime
from .config import KNOWLEDGE_BASE_DIR

class PermanentMemory:
    """
    永久记忆模块
    存储用户设定的长期规则，不受话题影响
    支持自动识别、修正、删除规则
    """
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.db_path = os.path.join(KNOWLEDGE_BASE_DIR, "permanent_rules.db")
        os.makedirs(KNOWLEDGE_BASE_DIR, exist_ok=True)
        self._init_database()
        self._log("✅ 永久记忆模块已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_database(self):
        """初始化 SQLite 数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS permanent_rules (
                id TEXT PRIMARY KEY,
                rule TEXT NOT NULL,
                source TEXT,
                category TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                usage_count INTEGER DEFAULT 0,
                last_used_at TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                modified_by_user BOOLEAN DEFAULT 0
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_category ON permanent_rules(category)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_active ON permanent_rules(is_active)
        ''')
        
        conn.commit()
        conn.close()
    
    def add_rule(self, rule_text, source="user", category="general"):
        """
        添加永久规则
        自动识别规则内容并存储
        """
        rule_id = hashlib.md5(f"{rule_text}{datetime.now()}".encode()).hexdigest()[:16]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO permanent_rules 
            (id, rule, source, category, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (rule_id, rule_text, source, category, 
              datetime.now().isoformat(), datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        
        self._log(f"📝 添加永久规则：{rule_text[:50]}...")
        return {"success": True, "rule_id": rule_id}
    
    def identify_rules_from_text(self, text):
        """
        从聊天文本中自动识别规则
        AI 自动分析哪些内容应该作为永久规则
        """
        rules = []
        
        # 规则识别模式
        patterns = [
            r'(?:记住 | 牢记 | 务必 | 必须 | 一定).{0,50}(?:要 | 得 | 需要).{0,100}',
            r'(?:规则 | 规定 | 要求|原则).{0,50}(?:是 | 为 | 叫).{0,100}',
            r'(?:以后 | 今后 | 从此 | 永远).{0,50}(?:都 | 要 | 必须).{0,100}',
            r'(?:不要 | 不能 | 禁止 | 不准).{0,50}(?:做 | 说 | 使用).{0,100}',
            r'(?:我希望 | 我想要 | 我需要).{0,50}(?:你 | 助手).{0,100}',
            r'(?:每次 | 所有 | 任何).{0,50}(?:都 | 要 | 必须).{0,100}',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match) > 10 and len(match) < 500:
                    rules.append(match.strip())
        
        # 去重
        rules = list(set(rules))
        
        if rules:
            self._log(f"🔍 从文本中识别出 {len(rules)} 条规则")
        
        return rules
    
    def update_rule(self, rule_id, new_rule_text):
        """
        更新现有规则
        用户修正规则时调用
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE permanent_rules 
            SET rule = ?, updated_at = ?, modified_by_user = 1
            WHERE id = ?
        ''', (new_rule_text, datetime.now().isoformat(), rule_id))
        
        conn.commit()
        conn.close()
        
        self._log(f"✏️ 更新规则：{rule_id}")
        return {"success": True}
    
    def delete_rule(self, rule_id):
        """删除规则"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM permanent_rules WHERE id = ?
        ''', (rule_id,))
        
        conn.commit()
        conn.close()
        
        self._log(f"🗑️ 删除规则：{rule_id}")
        return {"success": True}
    
    def deactivate_rule(self, rule_id):
        """停用规则（不删除，只是标记为 inactive）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE permanent_rules 
            SET is_active = 0, updated_at = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), rule_id))
        
        conn.commit()
        conn.close()
        
        self._log(f"⏸️ 停用规则：{rule_id}")
        return {"success": True}
    
    def get_active_rules(self, category=None):
        """获取所有活跃的规则"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if category:
            cursor.execute('''
                SELECT id, rule, source, category, created_at, usage_count
                FROM permanent_rules
                WHERE is_active = 1 AND category = ?
                ORDER BY created_at DESC
            ''', (category,))
        else:
            cursor.execute('''
                SELECT id, rule, source, category, created_at, usage_count
                FROM permanent_rules
                WHERE is_active = 1
                ORDER BY created_at DESC
            ''')
        
        rules = []
        for row in cursor.fetchall():
            rules.append({
                "id": row[0],
                "rule": row[1],
                "source": row[2],
                "category": row[3],
                "created_at": row[4],
                "usage_count": row[5]
            })
        
        conn.close()
        return rules
    
    def get_rules_for_context(self, user_input):
        """
        根据用户输入获取相关的规则
        用于在 AI 回复时应用规则
        """
        all_rules = self.get_active_rules()
        relevant_rules = []
        
        user_input_lower = user_input.lower()
        
        for rule in all_rules:
            rule_text_lower = rule["rule"].lower()
            
            # 简单的相关性匹配
            # 可以扩展为更复杂的语义匹配
            words = rule_text_lower.split()
            match_count = sum(1 for word in words if len(word) > 2 and word in user_input_lower)
            
            if match_count >= 2 or rule["category"] == "general":
                relevant_rules.append(rule)
                # 增加使用计数
                self._increment_usage(rule["id"])
        
        return relevant_rules
    
    def _increment_usage(self, rule_id):
        """增加规则使用计数"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE permanent_rules 
            SET usage_count = usage_count + 1, last_used_at = ?
            WHERE id = ?
        ''', (datetime.now().isoformat(), rule_id))
        
        conn.commit()
        conn.close()
    
    def search_rules(self, keyword):
        """搜索规则"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, rule, source, category, created_at
            FROM permanent_rules
            WHERE rule LIKE ? AND is_active = 1
            ORDER BY created_at DESC
        ''', (f"%{keyword}%",))
        
        rules = []
        for row in cursor.fetchall():
            rules.append({
                "id": row[0],
                "rule": row[1],
                "source": row[2],
                "category": row[3],
                "created_at": row[4]
            })
        
        conn.close()
        return rules
    
    def export_rules(self, filepath):
        """导出规则到 JSON 文件"""
        rules = self.get_active_rules()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(rules, f, indent=2, ensure_ascii=False)
        
        self._log(f"📤 导出 {len(rules)} 条规则到：{filepath}")
        return {"success": True, "count": len(rules)}
    
    def import_rules(self, filepath):
        """从 JSON 文件导入规则"""
        with open(filepath, 'r', encoding='utf-8') as f:
            rules = json.load(f)
        
        count = 0
        for rule in rules:
            self.add_rule(
                rule.get("rule", ""),
                source=rule.get("source", "imported"),
                category=rule.get("category", "general")
            )
            count += 1
        
        self._log(f"📥 导入 {count} 条规则")
        return {"success": True, "count": count}
    
    def get_statistics(self):
        """获取规则统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 总规则数
        cursor.execute('SELECT COUNT(*) FROM permanent_rules WHERE is_active = 1')
        total = cursor.fetchone()[0]
        
        # 按分类统计
        cursor.execute('''
            SELECT category, COUNT(*) 
            FROM permanent_rules 
            WHERE is_active = 1 
            GROUP BY category
        ''')
        by_category = dict(cursor.fetchall())
        
        # 总使用次数
        cursor.execute('SELECT SUM(usage_count) FROM permanent_rules WHERE is_active = 1')
        total_usage = cursor.fetchone()[0] or 0
        
        conn.close()
        
        return {
            "total_rules": total,
            "by_category": by_category,
            "total_usage": total_usage
        }
    
    def cleanup_old_rules(self, days=365):
        """清理长期未使用的规则"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cutoff_date = datetime.now()
        cutoff_date = cutoff_date.replace(year=cutoff_date.year - (days // 365))
        
        cursor.execute('''
            UPDATE permanent_rules 
            SET is_active = 0
            WHERE last_used_at < ? AND usage_count = 0
        ''', (cutoff_date.isoformat(),))
        
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        if deleted > 0:
            self._log(f"🧹 清理了 {deleted} 条长期未使用的规则")
        
        return {"success": True, "deleted": deleted}
    def apply_rules_to_context(self, user_input, ai_response):
        """
        将规则应用到 AI 回复中
        确保 AI 的回复符合用户设定的规则
        """
        relevant_rules = self.get_rules_for_context(user_input)
        
        if not relevant_rules:
            return ai_response
        
        # 检查 AI 回复是否违反规则
        violations = self._check_violations(ai_response, relevant_rules)
        
        if violations:
            self._log(f"⚠️ 发现 {len(violations)} 条规则违反")
            # 修正 AI 回复
            corrected_response = self._correct_response(ai_response, violations)
            return corrected_response
        
        return ai_response
    
    def _check_violations(self, response, rules):
        """检查回复是否违反规则"""
        violations = []
        response_lower = response.lower()
        
        for rule in rules:
            rule_text = rule["rule"].lower()
            
            # 检查禁止类规则
            if any(word in rule_text for word in ['不要', '不能', '禁止', '不准', '别']):
                # 提取禁止的内容
                forbidden_pattern = r'(?:不要 | 不能 | 禁止 | 不准 | 别).{0,20}(?:做 | 说 | 使用 | 提).{0,20}'
                matches = re.findall(forbidden_pattern, rule_text)
                for match in matches:
                    if match in response_lower:
                        violations.append({
                            "rule_id": rule["id"],
                            "rule": rule["rule"],
                            "violation": match
                        })
            
            # 检查必须类规则
            if any(word in rule_text for word in ['必须', '务必', '一定', '要']):
                # 检查是否满足要求
                required_pattern = r'(?:必须 | 务必 | 一定 | 要).{0,20}(?:做 | 说 | 使用 | 包括).{0,50}'
                matches = re.findall(required_pattern, rule_text)
                for match in matches:
                    if match not in response_lower:
                        violations.append({
                            "rule_id": rule["id"],
                            "rule": rule["rule"],
                            "violation": f"缺少必需内容：{match}"
                        })
        
        return violations
    
    def _correct_response(self, response, violations):
        """修正违反规则的回复"""
        corrected = response
        
        for violation in violations:
            rule = violation["rule"]
            
            # 添加规则说明到回复中
            correction_note = f"\n\n【根据规则修正】{rule}"
            corrected += correction_note
            
            self._log(f"✏️ 已根据规则修正回复")
        
        return corrected
    
    def auto_update_rules_from_feedback(self, user_feedback, original_rule_id):
        """
        根据用户反馈自动更新规则
        用户说"这个规则不对"时调用
        """
        # 分析用户反馈
        feedback_lower = user_feedback.lower()
        
        if any(word in feedback_lower for word in ['不对', '错误', '错了', '修改', '改一下']):
            # 用户要求修改规则
            self._log(f"📝 用户要求修改规则：{original_rule_id}")
            
            # 提取新的规则内容
            new_rule_pattern = r'(?:应该是 | 改成 | 改为 | 变成).{0,100}'
            matches = re.findall(new_rule_pattern, user_feedback)
            
            if matches:
                new_rule = matches[0].strip()
                self.update_rule(original_rule_id, new_rule)
                return {"success": True, "action": "updated", "new_rule": new_rule}
            else:
                # 无法提取新规则，停用旧规则
                self.deactivate_rule(original_rule_id)
                return {"success": True, "action": "deactivated"}
        
        elif any(word in feedback_lower for word in ['删除', '去掉', '不要这个']):
            # 用户要求删除规则
            self.delete_rule(original_rule_id)
            self._log(f"🗑️ 用户要求删除规则：{original_rule_id}")
            return {"success": True, "action": "deleted"}
        
        return {"success": False, "action": "none"}
    
    def merge_duplicate_rules(self):
        """合并重复的规则"""
        rules = self.get_active_rules()
        
        # 按内容相似度分组
        groups = {}
        for rule in rules:
            # 简单去重：完全相同的内容
            content_hash = hashlib.md5(rule["rule"].encode()).hexdigest()
            if content_hash not in groups:
                groups[content_hash] = []
            groups[content_hash].append(rule)
        
        merged_count = 0
        for content_hash, group in groups.items():
            if len(group) > 1:
                # 保留最早创建的，删除其他
                group.sort(key=lambda x: x["created_at"])
                keep = group[0]
                for duplicate in group[1:]:
                    self.deactivate_rule(duplicate["id"])
                    merged_count += 1
        
        if merged_count > 0:
            self._log(f"🔀 合并了 {merged_count} 条重复规则")
        
        return {"success": True, "merged": merged_count}
    
    def validate_rules(self):
        """验证规则的有效性"""
        rules = self.get_active_rules()
        invalid_rules = []
        
        for rule in rules:
            # 检查规则是否为空
            if not rule["rule"] or len(rule["rule"].strip()) < 5:
                invalid_rules.append(rule["id"])
                continue
            
            # 检查规则是否过长
            if len(rule["rule"]) > 1000:
                invalid_rules.append(rule["id"])
                continue
            
            # 检查规则是否包含矛盾内容
            rule_lower = rule["rule"].lower()
            if '必须' in rule_lower and '不要' in rule_lower:
                # 可能包含矛盾，需要人工检查
                self._log(f"⚠️ 规则可能包含矛盾：{rule['id']}")
        
        # 停用无效规则
        for rule_id in invalid_rules:
            self.deactivate_rule(rule_id)
        
        if invalid_rules:
            self._log(f"⚠️ 停用了 {len(invalid_rules)} 条无效规则")
        
        return {
            "success": True,
            "total": len(rules),
            "invalid": len(invalid_rules),
            "invalid_ids": invalid_rules
        }
    
    def get_context_string(self):
        """
        获取所有规则的上下文字符串
        用于传递给 AI 模型
        """
        rules = self.get_active_rules()
        
        if not rules:
            return "\n【永久规则】无"
        
        context = "\n【永久规则】（必须遵守）\n"
        for i, rule in enumerate(rules, 1):
            context += f"{i}. {rule['rule']}\n"
        
        context += f"（共{len(rules)}条规则）\n"
        return context
    
    def analyze_rule_usage(self):
        """分析规则使用情况，优化规则库"""
        rules = self.get_active_rules()
        
        # 按使用次数排序
        rules.sort(key=lambda x: x["usage_count"], reverse=True)
        
        # 找出未使用的规则
        unused = [r for r in rules if r["usage_count"] == 0]
        
        # 找出高频使用的规则
        high_usage = [r for r in rules if r["usage_count"] >= 10]
        
        analysis = {
            "total": len(rules),
            "unused": len(unused),
            "high_usage": len(high_usage),
            "unused_rules": unused[:5],  # 只显示前 5 个
            "high_usage_rules": high_usage[:5]
        }
        
        self._log(f"📊 规则使用分析：{len(unused)}条未使用，{len(high_usage)}条高频使用")
        
        return analysis
    
    def suggest_rule_improvements(self):
        """建议规则改进"""
        analysis = self.analyze_rule_usage()
        suggestions = []
        
        # 建议删除长期未使用的规则
        if analysis["unused"] > 0:
            suggestions.append(f"考虑删除或修改 {analysis['unused']} 条从未使用过的规则")
        
        # 建议推广高频规则
        if analysis["high_usage"] > 0:
            suggestions.append(f"{analysis['high_usage']} 条规则使用频繁，可以考虑优化")
        
        # 建议合并相似规则
        rules = self.get_active_rules()
        similar_count = 0
        for i, rule1 in enumerate(rules):
            for rule2 in rules[i+1:]:
                if rule1["category"] == rule2["category"]:
                    # 简单相似度检查
                    words1 = set(rule1["rule"].split())
                    words2 = set(rule2["rule"].split())
                    similarity = len(words1 & words2) / len(words1 | words2)
                    if similarity > 0.7:
                        similar_count += 1
        
        if similar_count > 0:
            suggestions.append(f"发现 {similar_count} 对相似规则，可以考虑合并")
        
        return {
            "success": True,
            "suggestions": suggestions,
            "analysis": analysis
        }
    
    def backup_rules(self, backup_path=None):
        """备份规则数据库"""
        if not backup_path:
            backup_dir = os.path.join(KNOWLEDGE_BASE_DIR, "backups")
            os.makedirs(backup_dir, exist_ok=True)
            backup_path = os.path.join(backup_dir, f"permanent_rules_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        
        import shutil
        shutil.copy2(self.db_path, backup_path)
        
        self._log(f"💾 规则数据库已备份：{backup_path}")
        return {"success": True, "backup_path": backup_path}
    
    def restore_rules(self, backup_path):
        """从备份恢复规则数据库"""
        if not os.path.exists(backup_path):
            return {"success": False, "message": "备份文件不存在"}
        
        import shutil
        shutil.copy2(backup_path, self.db_path)
        
        self._log(f"🔄 规则数据库已恢复：{backup_path}")
        return {"success": True}
    
    def reset_all_rules(self, confirm=False):
        """重置所有规则（危险操作）"""
        if not confirm:
            return {"success": False, "message": "需要确认参数 confirm=True"}
        
        # 先备份
        self.backup_rules()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM permanent_rules')
        
        conn.commit()
        conn.close()
        
        self._log("⚠️ 所有规则已重置")
        return {"success": True, "message": "所有规则已重置，备份已创建"}
