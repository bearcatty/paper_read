import sqlite3
import os
import sys
import asyncio
import json

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import (
    init_db, create_or_update_translation_task, 
    update_translation_task_status, get_translation_task
)

async def test_task_management():
    print("--- Testing Task Management ---")
    section_id = "test_section_1"
    
    # 1. Create task
    create_or_update_translation_task(section_id, "running", 0, 10)
    task = get_translation_task(section_id)
    print(f"Task Created: {task}")
    assert task['status'] == 'running'
    assert task['total_chunks'] == 10
    
    # 2. Pause task
    update_translation_task_status(section_id, "paused")
    task = get_translation_task(section_id)
    print(f"Task Paused: {task}")
    assert task['status'] == 'paused'
    
    # 3. Resume task
    update_translation_task_status(section_id, "running")
    task = get_translation_task(section_id)
    print(f"Task Resumed: {task}")
    assert task['status'] == 'running'
    
    # 4. Abort task
    update_translation_task_status(section_id, "aborted")
    task = get_translation_task(section_id)
    print(f"Task Aborted: {task}")
    assert task['status'] == 'aborted'
    
    print("--- Task Management Tests Passed! ---\n")

async def main():
    init_db()
    await test_task_management()

if __name__ == "__main__":
    asyncio.run(main())
