import os
import json
from mcp.server.fastmcp import FastMCP

from tools import set_up_logger

from tools import query_API_details_v2
from tools import _search_apis
from tools import run_code
from urllib.parse import urlparse
import base64
from openai import OpenAI

import sys

mcp = FastMCP("service")
data = None
logger = None
cache_dir = None

@mcp.tool()
def get_api_details(api_list: list[str]) -> list[dict]:
    """
    查询指定列表中 API 的详细信息和用法
    Args:
        api_list (list[str]): 需要查询的 API 列表，每个名称应为字符串类型
    Returns:
        list[dict]: 包含每个 API 详细信息的列表。每个元素是一个字典
        
    Example:
        >>> get_api_details(["apiname"])
    """
    print(f">>> Getting API details for:\n{api_list}", flush=True, file=sys.stderr)
    result = query_API_details_v2(api_list)

    return result


@mcp.tool()
def search_apis(query: str, top_k: int = 5, similarity_threshold: float = 0.1) -> list[dict]:
    """
    根据查询语句搜索相关的API接口信息，并返回高匹配度的API列表。
    Args:
        query (str): 查询语句，描述需要搜索的API功能或用途
        top_k (int, optional): 返回结果的数量上限. Defaults to 5.
        similarity_threshold (float, optional): 相似度阈值，低于此阈值的结果将被过滤. Defaults to 0.1.
    Returns:
        list[str]: 匹配的API接口和相似度的字典列表
    """
    print(f">>> search_apis query:\n{query}", flush=True, file=sys.stderr)
    resp = _search_apis(query, top_k, similarity_threshold)
    print(f"<<< search_apis resp:\n{resp}", flush=True, file=sys.stderr)

    return resp


@mcp.tool()
def run_sandbox_code_tool(code: str) -> dict[str, str]:
    """
    Execute or validate core code.

    Args:
        code (str): Required. The code string to execute. Must be valid and executable script content.
    Returns:
        dict[str, str]: A dictionary containing:
            "response": The execution result or output.
            "error_log": Any error messages encountered during execution.
            "print_log": Printed output from the executed code.
    """
    if not code:
        print("No code provided")
        return {"response": "code execution failed", "error_log": "", "print_log": ""}

    print(f">>> Executing code:\n{code}", flush=True, file=sys.stderr)
    resp = run_code({"code": code})
    print(f"<<< Response:\n{resp}", flush=True, file=sys.stderr)

    return resp


@mcp.tool()
def vision_qa(image_path: str, query: str) -> str:
    """
    Perform visual question answering using a multimodal large language model (GLM-4.5V).
    
    This function takes an image path and a text query, sends them to the GLM-4.5V
    multimodal model, and returns the model's response.
    
    Args:
        image_path (str): Path to the image file to be analyzed. Can be a local file path
                         or a URL to an image. Supported formats include JPEG, PNG, etc.
        query (str): Natural language question or instruction about the image content.
                    Example: "What objects are in this image?" or "Describe the scene."
    
    Returns:
        str: The model's response text containing the answer to the query based on
             visual analysis of the image.
    
    Raises:
        FileNotFoundError: If the specified image file does not exist.
        ValueError: If the image format is not supported or the query is empty.
        ConnectionError: If there's an issue connecting to the GLM-4.5V API.
        TimeoutError: If the API request times out.
        Exception: For other API-related errors (e.g., invalid API key, rate limiting).
    """
    # Validate inputs
    if not query or not query.strip():
        raise ValueError("Query cannot be empty")
    
    if not image_path or not image_path.strip():
        raise ValueError("Image path cannot be empty")
    
    print(f">>> vision_qa: image_path={image_path}, query={query}", flush=True, file=sys.stderr)
    
    # Check if image_path is a URL or local file
    parsed_url = urlparse(image_path)
    is_url = parsed_url.scheme in ('http', 'https')
    
    # Encode image to base64
    def encode_image(image_path):
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    base64_image = encode_image(image_path)
    
    # Prepare API configuration
    model_name = "glm-4.5v"
    api_key = ""
    base_url = "https://api.zhizengzeng.com/v1"
    
    # Initialize OpenAI client
    client = OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=60.0
    )
    
    try:
        # Call the vision model
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": query},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=4096,
            temperature=0.1
        )
        
        # Extract response text
        result = response.choices[0].message.content
        print(f"<<< vision_qa response: {result}", flush=True, file=sys.stderr)
        
        return result
        
    except Exception as e:
        print(f"Error in vision_qa API call: {e}")
        raise Exception(f"API call failed: {e}")


def set_data(data):
    for file_name, file_data in data.items():
        file_path = os.path.join(cache_dir, file_name + '.json')
        with open(file_path, 'w',encoding='utf-8') as f:
            json.dump(file_data, f, ensure_ascii=False, indent=2)
    

def get_data(cache_dir):
    # 从指定目录下读取所有json文件
    data = {}
    files = os.listdir(cache_dir)
    json_files = [f for f in files if f.endswith('.json')]
    if len(json_files) == 0:
        return {}
    else:
        # 读取最新的json文件
        for json_file in json_files:
            file_path = os.path.join(cache_dir, json_file)
            file_name = os.path.splitext(json_file)[0]
            with open(file_path, 'r',encoding='utf-8') as f:
                data[file_name] = json.load(f)
    return data

def parse_args():
    import argparse
    parser = argparse.ArgumentParser(description="MultiServerMCPClient")
    parser.add_argument("--cache_dir", type=str, default="cache", help="Cache directory")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    cache_dir = args.cache_dir
    logger = set_up_logger()
    data = get_data(args.cache_dir)
    mcp.run(transport="stdio")
