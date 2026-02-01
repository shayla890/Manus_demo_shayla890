"""
工具注册模块
维护所有可供智能体调用的工具列表
"""

from ddgs import DDGS

# 工具注册表
TOOLS = {
    "web_search": {
        "name": "web_search",
        "description": "联网搜索工具，用于从互联网获取最新信息、新闻、数据等。当需要查询实时信息、不确定的事实或需要最新数据时使用此工具。",
        "parameters": {
            "query": {
                "type": "string",
                "description": "搜索关键词，应该简洁明确，包含核心搜索意图",
                "required": True
            }
        },
        "examples": [
            {"query": "2024年诺贝尔物理学奖获得者"},
            {"query": "北京今日天气"},
            {"query": "Python 3.12 新特性"}
        ]
    }
}


def get_tool_by_name(name: str) -> dict | None:
    """根据名称获取工具定义"""
    return TOOLS.get(name)


def get_all_tools() -> list[dict]:
    """获取所有工具列表"""
    return list(TOOLS.values())


def format_tools_for_prompt() -> str:
    """将工具列表格式化为提示词可用的文本"""
    lines = []
    for i, tool in enumerate(TOOLS.values(), 1):
        lines.append(f"{i}. **{tool['name']}**")
        lines.append(f"   - 描述: {tool['description']}")
        lines.append(f"   - 参数:")
        for param_name, param_info in tool['parameters'].items():
            required = "必填" if param_info.get('required') else "可选"
            lines.append(f"     - {param_name} ({param_info['type']}, {required}): {param_info['description']}")
        lines.append("")
    return "\n".join(lines)


async def execute_tool(tool_name: str, tool_args: dict) -> str:
    """
    执行指定工具并返回结果
    
    Args:
        tool_name: 工具名称
        tool_args: 工具参数
        
    Returns:
        工具执行结果的字符串
    """
    if tool_name == "web_search":
        return await web_search(tool_args.get("query", ""))
    
    return f"[错误] 未知工具: {tool_name}"


async def web_search(query: str) -> str:
    """
    执行网络搜索
    
    使用 DDGS (DuckDuckGo Search) 进行搜索
    文档: https://pypi.org/project/ddgs/
    
    Args:
        query: 搜索关键词
        
    Returns:
        格式化的搜索结果字符串
    """
    if not query.strip():
        return "[错误] 搜索关键词不能为空"
    
    try:
        # 使用 DDGS 搜索
        results = DDGS().text(
            query, 
            max_results=5,
            region="cn-zh",  # 中文区域
            safesearch="moderate"
        )
        
        if not results:
            # 如果中文区域没结果，尝试全球搜索
            results = DDGS().text(
                query, 
                max_results=5,
                region="wt-wt",  # 全球
                safesearch="moderate"
            )
        
        if not results:
            return f"[搜索结果] 未找到与 '{query}' 相关的结果"
        
        # 格式化结果
        formatted = ["【搜索结果】"]
        for i, item in enumerate(results, 1):
            title = item.get("title", "无标题")
            body = item.get("body", "无内容")
            href = item.get("href", "")
            
            # 截取内容，避免过长
            if len(body) > 200:
                body = body[:200] + "..."
            
            formatted.append(f"{i}. {title}")
            formatted.append(f"   {body}")
            formatted.append(f"   来源: {href}")
            formatted.append("")
        
        return "\n".join(formatted)
        
    except Exception as e:
        return f"[搜索错误] {str(e)}"
