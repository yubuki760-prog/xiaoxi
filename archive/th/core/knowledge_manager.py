# ==================== 知识管理器 ====================
import os
import sqlite3
import json
import hashlib
import requests
import time
from datetime import datetime, timedelta
from .config import KNOWLEDGE_BASE_DIR

class KnowledgeManager:
    """
    知识管理器
    管理 AI 学习到的所有知识
    支持时效性管理、多源验证、实践验证
    """
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        self.db_path = os.path.join(KNOWLEDGE_BASE_DIR, "knowledge_base.db")
        os.makedirs(KNOWLEDGE_BASE_DIR, exist_ok=True)
        self._init_database()
        self._log("✅ 知识管理器已初始化")
    
    def _log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
    
    def _init_database(self):
        """初始化 SQLite 数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 知识库表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS knowledge (
                id TEXT PRIMARY KEY,
                topic TEXT,
                subtopic TEXT,
                content TEXT NOT NULL,
                content_type TEXT,
                source TEXT,
                source_url TEXT,
                confidence REAL DEFAULT 0.5,
                weight REAL DEFAULT 1.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_verified TIMESTAMP,
                verification_count INTEGER DEFAULT 0,
                success_count INTEGER DEFAULT 0,
                fail_count INTEGER DEFAULT 0,
                is_verified BOOLEAN DEFAULT 0,
                tags TEXT
            )
        ''')
        
        # 知识权重表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS knowledge_weights (
                id TEXT PRIMARY KEY,
                knowledge_id TEXT,
                current_weight REAL DEFAULT 1.0,
                decay_rate REAL DEFAULT 0.1,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                next_verification TIMESTAMP,
                FOREIGN KEY (knowledge_id) REFERENCES knowledge(id)
            )
        ''')
        
        # 学习资源表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS learning_resources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT,
                url TEXT,
                description TEXT,
                quality_score REAL DEFAULT 0.5,
                verified BOOLEAN DEFAULT 0,
                usage_count INTEGER DEFAULT 0,
                success_count INTEGER DEFAULT 0,
                fail_count INTEGER DEFAULT 0,
                last_used TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_topic ON knowledge(topic)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_verified ON knowledge(is_verified)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_weight ON knowledge(weight)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_resource_type ON learning_resources(type)')
        
        conn.commit()
        conn.close()
        
        # 插入默认学习资源
        self._init_default_resources()
    
    def _init_default_resources(self):
        """初始化默认学习资源"""
        default_resources = [
            {
                "id": "res_001",
                "name": "百度搜索",
                "type": "search_engine",
                "url": "https://www.baidu.com/s?wd={query}",
                "description": "通用搜索引擎",
                "quality_score": 0.7,
                "verified": 1
            },
            {
                "id": "res_002",
                "name": "GitHub",
                "type": "code_repository",
                "url": "https://github.com/search?q={query}",
                "description": "代码仓库",
                "quality_score": 0.8,
                "verified": 1
            },
            {
                "id": "res_003",
                "name": "Stack Overflow",
                "type": "qa_forum",
                "url": "https://stackoverflow.com/search?q={query}",
                "description": "编程问答社区",
                "quality_score": 0.85,
                "verified": 1
            },
            {
                "id": "res_004",
                "name": "Python 官方文档",
                "type": "documentation",
                "url": "https://docs.python.org/3/search.html?q={query}",
                "description": "Python 官方文档",
                "quality_score": 0.95,
                "verified": 1
            },
            {
                "id": "res_005",
                "name": "菜鸟教程",
                "type": "tutorial",
                "url": "https://www.runoob.com/",
                "description": "中文编程教程",
                "quality_score": 0.7,
                "verified": 1
            }
        ]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for resource in default_resources:
            cursor.execute('''
                INSERT OR IGNORE INTO learning_resources 
                (id, name, type, url, description, quality_score, verified)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                resource["id"], resource["name"], resource["type"],
                resource["url"], resource["description"],
                resource["quality_score"], resource["verified"]
            ))
        
        conn.commit()
        conn.close()
    
    def add_knowledge(self, topic, content, content_type="text", 
                     source="unknown", source_url=None, tags=None):
        """
        添加新知识
        自动计算初始置信度和权重
        """
        knowledge_id = hashlib.md5(
            f"{topic}{content}{datetime.now()}".encode()
        ).hexdigest()[:16]
        
        # 根据来源计算初始置信度
        confidence = self._calculate_initial_confidence(source, source_url)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO knowledge 
            (id, topic, content, content_type, source, source_url, 
             confidence, weight, created_at, last_verified, tags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            knowledge_id, topic, content, content_type, source, source_url,
            confidence, 1.0, datetime.now().isoformat(),
            datetime.now().isoformat(),
            json.dumps(tags) if tags else None
        ))
        
        # 初始化权重记录
        next_verification = datetime.now() + timedelta(days=7)
        cursor.execute('''
            INSERT INTO knowledge_weights 
            (id, knowledge_id, current_weight, next_verification)
            VALUES (?, ?, ?, ?)
        ''', (knowledge_id, knowledge_id, 1.0, next_verification.isoformat()))
        
        conn.commit()
        conn.close()
        
        self._log(f"📚 添加知识：{topic} - {content[:50]}...")
        return {"success": True, "knowledge_id": knowledge_id, "confidence": confidence}
    
    def _calculate_initial_confidence(self, source, source_url):
        """根据来源计算初始置信度"""
        confidence_scores = {
            "official_documentation": 0.95,
            "github": 0.8,
            "stack_overflow": 0.85,
            "search_engine": 0.6,
            "tutorial": 0.7,
            "blog": 0.5,
            "unknown": 0.5
        }
        
        base_confidence = confidence_scores.get(source, 0.5)
        
        # 如果是官方域名，增加置信度
        if source_url:
            official_domains = ['python.org', 'github.com', 'stackoverflow.com', 
                               'microsoft.com', 'google.com']
            if any(domain in source_url for domain in official_domains):
                base_confidence = min(base_confidence + 0.1, 1.0)
        
        return base_confidence
    def verify_knowledge(self, knowledge_id):
        """
        验证知识的正确性
        通过网络核实、多源对比、实践验证
        """
        knowledge = self.get_knowledge(knowledge_id)
        if not knowledge:
            return {"success": False, "message": "知识不存在"}
        
        verification_result = {
            "knowledge_id": knowledge_id,
            "verified_at": datetime.now().isoformat(),
            "methods_used": [],
            "success": False,
            "new_confidence": knowledge["confidence"],
            "new_weight": knowledge["weight"]
        }
        
        # 方法 1: 多源对比
        if knowledge["content_type"] in ["text", "code", "api"]:
            similar_knowledge = self._find_similar_knowledge(knowledge["topic"], knowledge["content"])
            if len(similar_knowledge) >= 2:
                consistency = self._check_consistency(knowledge["content"], similar_knowledge)
                if consistency >= 0.66:  # 66% 一致
                    verification_result["methods_used"].append("multi_source")
                    verification_result["new_confidence"] += 0.1
                    self._log(f"✅ 多源验证通过：{knowledge_id}")
        
        # 方法 2: 网络核实
        if knowledge["source_url"]:
            is_valid = self._verify_url_still_valid(knowledge["source_url"])
            if is_valid:
                verification_result["methods_used"].append("url_check")
                verification_result["new_confidence"] += 0.05
                self._log(f"✅ 链接验证通过：{knowledge_id}")
        
        # 方法 3: 实践验证（针对代码类知识）
        if knowledge["content_type"] == "code":
            practice_result = self._verify_by_practice(knowledge["content"])
            if practice_result["success"]:
                verification_result["methods_used"].append("practice")
                verification_result["new_confidence"] += 0.2
                self._log(f"✅ 实践验证通过：{knowledge_id}")
        
        # 更新置信度
        verification_result["new_confidence"] = min(verification_result["new_confidence"], 1.0)
        
        # 更新数据库
        self._update_knowledge_verification(
            knowledge_id,
            verification_result["new_confidence"],
            verification_result["success"] or len(verification_result["methods_used"]) > 0
        )
        
        return verification_result
    
    def _find_similar_knowledge(self, topic, content, limit=5):
        """查找相似知识用于对比"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, topic, content, confidence
            FROM knowledge
            WHERE topic = ? AND is_verified = 1
            ORDER BY confidence DESC
            LIMIT ?
        ''', (topic, limit))
        
        similar = []
        for row in cursor.fetchall():
            similar.append({
                "id": row[0],
                "topic": row[1],
                "content": row[2],
                "confidence": row[3]
            })
        
        conn.close()
        return similar
    
    def _check_consistency(self, content, similar_knowledge):
        """检查内容一致性"""
        if not similar_knowledge:
            return 0
        
        consistent_count = 0
        for knowledge in similar_knowledge:
            # 简单文本相似度检查
            words1 = set(content.lower().split())
            words2 = set(knowledge["content"].lower().split())
            
            # 过滤掉常见词
            common_words = {'的', '了', '是', '在', '和', '与', '或', '等', '一个', '这个'}
            words1 = words1 - common_words
            words2 = words2 - common_words
            
            if len(words1 | words2) > 0:
                similarity = len(words1 & words2) / len(words1 | words2)
                if similarity > 0.5:
                    consistent_count += 1
        
        return consistent_count / len(similar_knowledge)
    
    def _verify_url_still_valid(self, url):
        """验证链接是否仍然有效"""
        try:
            resp = requests.head(url, timeout=10, allow_redirects=True)
            return resp.status_code == 200
        except:
            return False
    
    def _verify_by_practice(self, code_content):
        """通过实践验证代码知识"""
        # 这里调用代码执行器测试代码
        from .code_executor import CodeExecutor
        executor = CodeExecutor(self.log_callback)
        
        result = executor.execute(code_content, "验证知识")
        return result
    
    def _update_knowledge_verification(self, knowledge_id, new_confidence, is_verified):
        """更新知识验证信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE knowledge
            SET confidence = ?, is_verified = ?,
                last_verified = ?, verification_count = verification_count + 1
            WHERE id = ?
        ''', (new_confidence, 1 if is_verified else 0,
              datetime.now().isoformat(), knowledge_id))
        
        # 更新权重表
        next_verification = datetime.now() + timedelta(days=30)
        cursor.execute('''
            UPDATE knowledge_weights
            SET current_weight = ?, last_updated = ?, next_verification = ?
            WHERE knowledge_id = ?
        ''', (new_confidence, datetime.now().isoformat(),
              next_verification.isoformat(), knowledge_id))
        
        conn.commit()
        conn.close()
    
    def update_knowledge_weight(self, knowledge_id, success=True):
        """更新知识权重（成功/失败后调用）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if success:
            cursor.execute('''
                UPDATE knowledge
                SET success_count = success_count + 1,
                    confidence = MIN(confidence + 0.05, 1.0)
                WHERE id = ?
            ''', (knowledge_id,))
        else:
            cursor.execute('''
                UPDATE knowledge
                SET fail_count = fail_count + 1,
                    confidence = MAX(confidence - 0.1, 0.0)
                WHERE id = ?
            ''', (knowledge_id,))
        
        # 更新时间衰减
        cursor.execute('''
            UPDATE knowledge_weights
            SET current_weight = current_weight * 0.9,
                last_updated = CURRENT_TIMESTAMP
            WHERE knowledge_id = ?
        ''', (knowledge_id,))
        
        conn.commit()
        conn.close()
    
    def apply_time_decay(self):
        """应用时间衰减到所有知识"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 计算天数
        cursor.execute('''
            UPDATE knowledge_weights
            SET current_weight = current_weight * POWER(0.9, 
                (JULIANDAY('now') - JULIANDAY(last_updated)) / 30),
                last_updated = CURRENT_TIMESTAMP
        ''')
        
        updated = cursor.rowcount
        conn.commit()
        conn.close()
        
        if updated > 0:
            self._log(f"⏳ 已对 {updated} 条知识应用时间衰减")
        
        return {"success": True, "updated": updated}
    
    def get_knowledge(self, knowledge_id):
        """获取单条知识"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT k.*, w.current_weight, w.next_verification
            FROM knowledge k
            LEFT JOIN knowledge_weights w ON k.id = w.knowledge_id
            WHERE k.id = ?
        ''', (knowledge_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "id": row[0], "topic": row[1], "subtopic": row[2],
                "content": row[3], "content_type": row[4], "source": row[5],
                "source_url": row[6], "confidence": row[7], "weight": row[8],
                "created_at": row[9], "last_verified": row[10],
                "verification_count": row[11], "success_count": row[12],
                "fail_count": row[13], "is_verified": row[14], "tags": row[15],
                "current_weight": row[16], "next_verification": row[17]
            }
        return None
    
    def search_knowledge(self, keyword, topic=None, min_confidence=0.5):
        """搜索知识"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if topic:
            cursor.execute('''
                SELECT k.*, w.current_weight
                FROM knowledge k
                LEFT JOIN knowledge_weights w ON k.id = w.knowledge_id
                WHERE k.topic = ? AND k.content LIKE ? AND k.confidence >= ?
                ORDER BY k.confidence DESC, w.current_weight DESC
            ''', (topic, f"%{keyword}%", min_confidence))
        else:
            cursor.execute('''
                SELECT k.*, w.current_weight
                FROM knowledge k
                LEFT JOIN knowledge_weights w ON k.id = w.knowledge_id
                WHERE k.content LIKE ? AND k.confidence >= ?
                ORDER BY k.confidence DESC, w.current_weight DESC
            ''', (f"%{keyword}%", min_confidence))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "id": row[0], "topic": row[1], "content": row[3],
                "confidence": row[7], "weight": row[16],
                "is_verified": row[14]
            })
        
        conn.close()
        return results
    
    def get_knowledge_for_context(self, user_input):
        """根据用户输入获取相关知识"""
        keywords = user_input.split()
        all_knowledge = []
        
        for keyword in keywords:
            if len(keyword) > 2:  # 忽略太短的词
                results = self.search_knowledge(keyword, min_confidence=0.6)
                all_knowledge.extend(results)
        
        # 去重
        seen = set()
        unique_knowledge = []
        for k in all_knowledge:
            if k["id"] not in seen:
                seen.add(k["id"])
                unique_knowledge.append(k)
        
        # 按置信度和权重排序
        unique_knowledge.sort(key=lambda x: x["confidence"] * x["weight"], reverse=True)
        
        return unique_knowledge[:10]  # 返回前 10 条
    
    def get_pending_verification(self):
        """获取待验证的知识"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT k.id, k.topic, k.content, k.source_url, w.next_verification
            FROM knowledge k
            JOIN knowledge_weights w ON k.id = w.knowledge_id
            WHERE w.next_verification < CURRENT_TIMESTAMP
            ORDER BY w.next_verification ASC
            LIMIT 50
        ''')
        
        pending = []
        for row in cursor.fetchall():
            pending.append({
                "id": row[0], "topic": row[1], "content": row[2],
                "source_url": row[3], "next_verification": row[4]
            })
        
        conn.close()
        return pending
    
    def cleanup_low_confidence_knowledge(self, min_confidence=0.3):
        """清理低置信度知识"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM knowledge_weights
            WHERE knowledge_id IN (
                SELECT id FROM knowledge WHERE confidence < ?
            )
        ''', (min_confidence,))
        
        cursor.execute('''
            DELETE FROM knowledge WHERE confidence < ?
        ''', (min_confidence,))
        
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        
        if deleted > 0:
            self._log(f"🧹 清理了 {deleted} 条低置信度知识")
        
        return {"success": True, "deleted": deleted}
    
    def get_statistics(self):
        """获取知识统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 总知识数
        cursor.execute('SELECT COUNT(*) FROM knowledge')
        total = cursor.fetchone()[0]
        
        # 已验证知识数
        cursor.execute('SELECT COUNT(*) FROM knowledge WHERE is_verified = 1')
        verified = cursor.fetchone()[0]
        
        # 平均置信度
        cursor.execute('SELECT AVG(confidence) FROM knowledge')
        avg_confidence = cursor.fetchone()[0] or 0
        
        # 按主题统计
        cursor.execute('''
            SELECT topic, COUNT(*)
            FROM knowledge
            GROUP BY topic
            ORDER BY COUNT(*) DESC
            LIMIT 10
        ''')
        by_topic = dict(cursor.fetchall())
        
        conn.close()
        
        return {
            "total": total,
            "verified": verified,
            "verified_rate": verified / total if total > 0 else 0,
            "avg_confidence": avg_confidence,
            "by_topic": by_topic
        }
    
    def export_knowledge(self, filepath, topic=None):
        """导出知识到 JSON 文件"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if topic:
            cursor.execute('''
                SELECT * FROM knowledge WHERE topic = ?
            ''', (topic,))
        else:
            cursor.execute('SELECT * FROM knowledge')
        
        knowledge_list = []
        for row in cursor.fetchall():
            knowledge_list.append({
                "id": row[0], "topic": row[1], "subtopic": row[2],
                "content": row[3], "content_type": row[4], "source": row[5],
                "source_url": row[6], "confidence": row[7], "weight": row[8],
                "created_at": row[9], "is_verified": row[14], "tags": row[15]
            })
        
        conn.close()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(knowledge_list, f, indent=2, ensure_ascii=False)
        
        self._log(f"📤 导出 {len(knowledge_list)} 条知识到：{filepath}")
        return {"success": True, "count": len(knowledge_list)}
    
    def import_knowledge(self, filepath):
        """从 JSON 文件导入知识"""
        with open(filepath, 'r', encoding='utf-8') as f:
            knowledge_list = json.load(f)
        
        count = 0
        for knowledge in knowledge_list:
            self.add_knowledge(
                topic=knowledge.get("topic", "imported"),
                content=knowledge.get("content", ""),
                content_type=knowledge.get("content_type", "text"),
                source=knowledge.get("source", "imported"),
                source_url=knowledge.get("source_url"),
                tags=knowledge.get("tags")
            )
            count += 1
        
        self._log(f"📥 导入 {count} 条知识")
        return {"success": True, "count": count}
    
    def backup_database(self, backup_path=None):
        """备份知识数据库"""
        if not backup_path:
            backup_dir = os.path.join(KNOWLEDGE_BASE_DIR, "backups")
            os.makedirs(backup_dir, exist_ok=True)
            backup_path = os.path.join(backup_dir, f"knowledge_base_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        
        import shutil
        shutil.copy2(self.db_path, backup_path)
        
        self._log(f"💾 知识数据库已备份：{backup_path}")
        return {"success": True, "backup_path": backup_path}
