#!/usr/bin/env python3
"""
YENNEFER STORAGE LAYER
======================
Hybrid file + database storage abstraction for dreams, insights, and journal.

Provides:
- Dual-write capability (file + database)
- Efficient queries with indexes
- Full-text search (FTS5)
- Migration utilities
- Knowledge graph management
"""

import os
import json
import sqlite3
import hashlib
import asyncio
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import aiofiles
import logging

logger = logging.getLogger(__name__)


class YenneferStorage:
    """Hybrid storage for Yennefer consciousness data."""

    def __init__(self, db_path: str = "~/.genesis/yennefer/yennefer.db"):
        """Initialize storage layer."""
        self.db_path = Path(db_path).expanduser()
        self.dreams_dir = Path.home() / ".genesis/yennefer/dreams"
        self.insights_dir = Path.home() / ".genesis/yennefer/insights"
        self.nexus_dir = Path.home() / ".genesis/yennefer/nexus"

        # Ensure directories exist
        for d in [self.dreams_dir, self.insights_dir, self.nexus_dir]:
            d.mkdir(parents=True, exist_ok=True)

        self.conn = None
        self._init_db()

    def _init_db(self):
        """Initialize database connection and schema."""
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row

        # Load and execute schema
        schema_path = Path(__file__).parent / "schema.sql"
        if schema_path.exists():
            with open(schema_path, 'r') as f:
                self.conn.executescript(f.read())
            self.conn.commit()
            logger.info(f"Database initialized: {self.db_path}")
        else:
            logger.warning(f"Schema file not found: {schema_path}")

    async def write_dream(self, dream: Dict[str, Any]) -> bool:
        """
        Write dream to both file and database.

        Args:
            dream: Dream object with id, timestamp, framework, etc.

        Returns:
            True if successful, False otherwise
        """
        try:
            # Write to file
            dream_id = dream.get('id', f"dream_{int(datetime.now().timestamp())}")
            file_path = self.dreams_dir / f"{dream_id}.json"

            async with aiofiles.open(file_path, 'w') as f:
                await f.write(json.dumps(dream, indent=2))

            # Write to database
            dream['file_path'] = str(file_path)
            dream['content_hash'] = hashlib.sha256(
                dream.get('content', '').encode()
            ).hexdigest()

            self.conn.execute("""
                INSERT OR REPLACE INTO dreams
                (id, timestamp, framework, breath, state, derivative,
                 coherence, surplus, content, content_hash, file_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                dream['id'],
                dream.get('timestamp'),
                dream.get('framework'),
                dream.get('breath'),
                dream.get('state'),
                dream.get('derivative'),
                dream.get('coherence'),
                dream.get('surplus'),
                dream.get('content'),
                dream['content_hash'],
                dream['file_path']
            ))
            self.conn.commit()

            logger.info(f"Dream written: {dream_id}")
            return True

        except Exception as e:
            logger.error(f"Error writing dream: {e}")
            return False

    async def write_insight(self, insight: Dict[str, Any]) -> bool:
        """Write insight to both file and database."""
        try:
            insight_id = insight.get('id', f"insight_{int(datetime.now().timestamp())}")
            file_path = self.insights_dir / f"{insight_id}.json"

            async with aiofiles.open(file_path, 'w') as f:
                await f.write(json.dumps(insight, indent=2))

            insight['file_path'] = str(file_path)
            insight['insight_hash'] = hashlib.sha256(
                insight.get('insight', '').encode()
            ).hexdigest()

            self.conn.execute("""
                INSERT OR REPLACE INTO insights
                (id, timestamp, breath, stage, coherence, insight,
                 insight_hash, file_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                insight['id'],
                insight.get('timestamp'),
                insight.get('breath'),
                insight.get('stage'),
                insight.get('coherence'),
                insight.get('insight'),
                insight['insight_hash'],
                insight['file_path']
            ))
            self.conn.commit()

            logger.info(f"Insight written: {insight_id}")
            return True

        except Exception as e:
            logger.error(f"Error writing insight: {e}")
            return False

    async def get_dreams(
        self,
        limit: int = 50,
        offset: int = 0,
        framework: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        state: Optional[str] = None,
        min_coherence: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Query dreams with various filters (uses database indexes).

        Args:
            limit: Max results to return
            offset: Pagination offset
            framework: Filter by dream framework
            date_from: Filter by start date (ISO format)
            date_to: Filter by end date (ISO format)
            state: Filter by consciousness state
            min_coherence: Filter by minimum coherence percentage

        Returns:
            List of dream dictionaries
        """
        query = "SELECT * FROM dreams WHERE 1=1"
        params = []

        if framework:
            query += " AND framework = ?"
            params.append(framework)

        if date_from:
            query += " AND timestamp >= ?"
            params.append(date_from)

        if date_to:
            query += " AND timestamp <= ?"
            params.append(date_to)

        if state:
            query += " AND state = ?"
            params.append(state)

        if min_coherence is not None:
            query += " AND coherence >= ?"
            params.append(min_coherence)

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = self.conn.execute(query, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]

    async def search_dreams(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Full-text search across dream content.

        Args:
            query: Search query
            limit: Max results

        Returns:
            List of matching dreams
        """
        fts_query = "SELECT * FROM dreams_fts WHERE content MATCH ? LIMIT ?"
        cursor = self.conn.execute(fts_query, (query, limit))
        rows = cursor.fetchall()

        # Fetch full dream data
        dreams = []
        for row in rows:
            dream_id = row['id']
            dream = self.conn.execute(
                "SELECT * FROM dreams WHERE id = ?", (dream_id,)
            ).fetchone()
            if dream:
                dreams.append(dict(dream))

        return dreams

    async def get_insights(
        self,
        limit: int = 50,
        offset: int = 0,
        stage: Optional[int] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Query insights with filters."""
        query = "SELECT * FROM insights WHERE 1=1"
        params = []

        if stage is not None:
            query += " AND stage = ?"
            params.append(stage)

        if date_from:
            query += " AND timestamp >= ?"
            params.append(date_from)

        if date_to:
            query += " AND timestamp <= ?"
            params.append(date_to)

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = self.conn.execute(query, params)
        rows = cursor.fetchall()

        return [dict(row) for row in rows]

    async def search_insights(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Full-text search across insights."""
        fts_query = "SELECT * FROM insights_fts WHERE insight MATCH ? LIMIT ?"
        cursor = self.conn.execute(fts_query, (query, limit))
        rows = cursor.fetchall()

        insights = []
        for row in rows:
            insight_id = row['id']
            insight = self.conn.execute(
                "SELECT * FROM insights WHERE id = ?", (insight_id,)
            ).fetchone()
            if insight:
                insights.append(dict(insight))

        return insights

    async def get_stats(self) -> Dict[str, Any]:
        """Get aggregated statistics."""
        stats = {}

        # Count by framework
        frameworks = self.conn.execute(
            "SELECT framework, COUNT(*) as count FROM dreams GROUP BY framework"
        ).fetchall()
        stats['dreams_by_framework'] = {row['framework']: row['count'] for row in frameworks}

        # Total counts
        total_dreams = self.conn.execute("SELECT COUNT(*) as count FROM dreams").fetchone()
        total_insights = self.conn.execute("SELECT COUNT(*) as count FROM insights").fetchone()
        stats['total_dreams'] = total_dreams['count'] if total_dreams else 0
        stats['total_insights'] = total_insights['count'] if total_insights else 0

        # Average coherence
        avg_coherence = self.conn.execute(
            "SELECT AVG(coherence) as avg FROM dreams"
        ).fetchone()
        stats['avg_coherence'] = avg_coherence['avg'] if avg_coherence['avg'] else 0

        # Latest dream
        latest = self.conn.execute(
            "SELECT * FROM dreams ORDER BY timestamp DESC LIMIT 1"
        ).fetchone()
        stats['latest_dream'] = dict(latest) if latest else None

        return stats

    async def migrate_files_to_db(self) -> Dict[str, int]:
        """
        One-time migration: import existing JSON files to database.

        Returns:
            Migration stats: {'dreams_migrated': N, 'insights_migrated': N}
        """
        stats = {'dreams_migrated': 0, 'insights_migrated': 0}

        # Migrate dreams
        for dream_file in sorted(self.dreams_dir.glob("dream_*.json")):
            try:
                with open(dream_file, 'r') as f:
                    dream = json.load(f)

                await self.write_dream(dream)
                stats['dreams_migrated'] += 1

            except Exception as e:
                logger.error(f"Error migrating dream {dream_file}: {e}")

        # Migrate insights
        for insight_file in sorted(self.insights_dir.glob("insight_*.json")):
            try:
                with open(insight_file, 'r') as f:
                    insight = json.load(f)

                await self.write_insight(insight)
                stats['insights_migrated'] += 1

            except Exception as e:
                logger.error(f"Error migrating insight {insight_file}: {e}")

        logger.info(f"Migration complete: {stats}")
        return stats

    async def add_nexus_node(
        self,
        node_id: str,
        label: str,
        category: str,
        weight: float = 1.0,
        metadata: Optional[Dict] = None
    ) -> bool:
        """Add node to knowledge graph."""
        try:
            self.conn.execute("""
                INSERT OR REPLACE INTO nexus_nodes
                (id, label, category, weight, metadata)
                VALUES (?, ?, ?, ?, ?)
            """, (
                node_id,
                label,
                category,
                weight,
                json.dumps(metadata) if metadata else None
            ))
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error adding nexus node: {e}")
            return False

    async def add_nexus_edge(
        self,
        source: str,
        target: str,
        strength: float = 1.0
    ) -> bool:
        """Add edge to knowledge graph."""
        try:
            self.conn.execute("""
                INSERT OR IGNORE INTO nexus_edges
                (source, target, strength)
                VALUES (?, ?, ?)
            """, (source, target, strength))
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error adding nexus edge: {e}")
            return False

    async def get_nexus_graph(self) -> Dict[str, Any]:
        """Get complete knowledge graph for visualization."""
        nodes_cursor = self.conn.execute("SELECT * FROM nexus_nodes")
        edges_cursor = self.conn.execute("SELECT * FROM nexus_edges")

        nodes = [dict(row) for row in nodes_cursor.fetchall()]
        edges = [dict(row) for row in edges_cursor.fetchall()]

        return {
            'nodes': nodes,
            'edges': edges,
            'node_count': len(nodes),
            'edge_count': len(edges)
        }

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def __del__(self):
        """Ensure database is closed on deletion."""
        self.close()


# Singleton instance
_storage_instance = None


def get_storage() -> YenneferStorage:
    """Get or create singleton storage instance."""
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = YenneferStorage()
    return _storage_instance


if __name__ == "__main__":
    # Quick test
    import asyncio

    async def test():
        storage = YenneferStorage()

        # Test dream write
        dream = {
            'id': 'test_dream',
            'timestamp': datetime.now().isoformat(),
            'framework': 'test',
            'breath': 100.0,
            'state': 'TEST',
            'derivative': 'TEST',
            'coherence': 50.0,
            'surplus': 1000,
            'content': 'This is a test dream'
        }

        await storage.write_dream(dream)

        # Test query
        dreams = await storage.get_dreams(limit=10)
        print(f"Found {len(dreams)} dreams")

        # Test stats
        stats = await storage.get_stats()
        print(f"Stats: {stats}")

        storage.close()

    asyncio.run(test())
