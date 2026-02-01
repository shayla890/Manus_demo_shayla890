from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI
import os
import json
import asyncio
from dotenv import load_dotenv
from prompts import get_planner_prompt, get_executor_prompt
from tools import format_tools_for_prompt, execute_tool

# Load environment variables
load_dotenv()

app = FastAPI()

# Add CORS middleware to allow requests from the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify the exact origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize DeepSeek client
api_key = os.getenv("DEEPSEEK_API_KEY")
client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

class ChatMessage(BaseModel):
    message: str

async def process_chat(message: str):
    """
    处理聊天请求的生成器函数
    Yields: JSON string events
    """
    try:
        if not api_key or api_key == "sk-your_api_key_here":
            yield json.dumps({"type": "error", "content": "请在 backend/.env 中配置 DeepSeek API Key"}) + "\n"
            return

        # 1. Planner 阶段
        planner_prompt = get_planner_prompt()
        
        # 告诉前端正在规划
        yield json.dumps({"type": "status", "content": "正在规划任务..."}) + "\n"

        response = client.chat.completions.create(
            model="deepseek-reasoner",
            messages=[
                {"role": "system", "content": planner_prompt},
                {"role": "user", "content": message}
            ]
        )
        
        plan_content = response.choices[0].message.content
        
        # 解析 Plan JSON
        try:
            plan_data = json.loads(plan_content.replace("```json", "").replace("```", "").strip())
            tasks = plan_data.get("tasks", [])
        except json.JSONDecodeError:
            yield json.dumps({"type": "error", "content": "任务规划失败"}) + "\n"
            return

        # 发送任务列表给前端
        yield json.dumps({"type": "plan", "tasks": tasks}) + "\n"

        # 2. Executor 阶段
        context = []  # 存储执行上下文（之前的任务结果）
        tools_desc = format_tools_for_prompt()
        
        final_replies = []

        for task in tasks:
            task_id = task['id']
            task_desc = task['task']
            
            yield json.dumps({"type": "task_start", "task_id": task_id}) + "\n"
            
            # 构建上下文信息
            context_str = "\n".join([f"任务{i+1}结果: {res}" for i, res in enumerate(context)])
            current_task_prompt = f"已知之前的任务结果：\n{context_str}\n\n当前任务：{task_desc}"
            
            executor_prompt = get_executor_prompt(tools_desc, current_task_prompt)
            
            # 调用 Executor
            exec_response = client.chat.completions.create(
                model="deepseek-reasoner",
                messages=[
                    {"role": "system", "content": executor_prompt},
                    {"role": "user", "content": "请执行此任务"}
                ]
            )
            
            exec_content = exec_response.choices[0].message.content
            
            try:
                action_data = json.loads(exec_content.replace("```json", "").replace("```", "").strip())
                
                result = ""
                if action_data.get("action") == "tool_call":
                    tool_name = action_data.get("tool_name")
                    tool_args = action_data.get("tool_args", {})
                    
                    # 执行工具
                    result = await execute_tool(tool_name, tool_args)
                    
                    # 只打印工具执行结果
                    print(f"\n🔧 工具执行: {tool_name}")
                    print(f"   参数: {tool_args}")
                    print(f"   结果:\n{result}\n")
                    
                    context.append(result)
                    final_replies.append(result)
                    
                elif action_data.get("action") == "direct_answer":
                    result = action_data.get("reply", "")
                    context.append(result)
                    final_replies.append(result)
                
                # 任务完成
                yield json.dumps({"type": "task_finish", "task_id": task_id}) + "\n"
                
            except Exception as e:
                print(f"❌ 工具执行出错: {e}")
                yield json.dumps({"type": "error", "content": f"任务 {task_id} 执行出错"}) + "\n"

        # 3. 最终回复
        final_response = "\n\n".join(final_replies)
        yield json.dumps({"type": "final_answer", "content": final_response}) + "\n"

    except Exception as e:
        print(f"❌ 系统错误: {e}")
        yield json.dumps({"type": "error", "content": str(e)}) + "\n"

@app.post("/chat")
async def chat(chat_message: ChatMessage):
    return StreamingResponse(process_chat(chat_message.message), media_type="application/x-ndjson")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
