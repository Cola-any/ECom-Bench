import requests
import re
import base64
from openai import OpenAI

class ChatCompletionMessage:
    def __init__(self, content, role='assistant', refusal=None, audio=None, function_call=None, tool_calls=None):
        self.content = content
        self.role = role
        self.refusal = refusal
        self.audio = audio
        self.function_call = function_call
        self.tool_calls = tool_calls
    
    def __str__(self):
        return f"ChatCompletionMessage(content='{self.content}', refusal={self.refusal}, role='{self.role}', audio={self.audio}, function_call={self.function_call}, tool_calls={self.tool_calls})"

    def model_dump(self):
        return {
            "role": self.role,
            "content": self.content,
            "refusal": self.refusal,
            "audio": self.audio,
            "function_call": self.function_call,
            "tool_calls": self.tool_calls
        }

API_SECRET_KEY = "";
BASE_URL = "https://api.zhizengzeng.com/v1/" 

class GLM_45VModelClient:
    def __init__(self, console=None):
        self.console = console
        # self.url_pattern = r'https?://[^\s<>"]+?(?:jpg|jpeg|gif|png|webp)'
        self.url_pattern = r'/home/xiah[^\s<>"]+?\.(?:jpg|jpeg|png)'
        
    def create_response(self, messages):
        def encode_image(image_path):
            with open(image_path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")

        client = OpenAI(api_key=API_SECRET_KEY, base_url=BASE_URL)

        new_messages = []

        # 匹配图片路径（你给的规则）
        img_pattern = r'/home/xiah[^\s<>"]+?\.(?:jpg|jpeg|png)'

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            # 找出所有图片路径
            image_paths = re.findall(img_pattern, content)

            # 把文本里的图片路径去掉（避免重复）
            clean_text = re.sub(img_pattern, '', content).strip()

            # 构造多模态 content
            multimodal_content = []

            # 先放文本
            if clean_text:
                multimodal_content.append({
                    "type": "text",
                    "text": clean_text
                })

            # 再放图片（支持多张）
            for path in image_paths:
                try:
                    base64_image = encode_image(path)
                    multimodal_content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        }
                    })
                except Exception as e:
                    print(f"图片读取失败: {path}, error: {e}")

            # 如果没有图片，就保持原格式
            if not multimodal_content:
                new_messages.append({
                    "role": role,
                    "content": content
                })
            else:
                new_messages.append({
                    "role": role,
                    "content": multimodal_content
                })

        # 调用模型
        resp = client.chat.completions.create(
            model="glm-4.5v",
            messages=new_messages
        )
        if resp:
            result = resp.choices[0].message.content
            try:
                multimodal_reply = result
                response_obj = ChatCompletionMessage(
                    content=multimodal_reply,
                    role='assistant',
                    refusal=None,
                    audio=None,
                    function_call=None,
                    tool_calls=None
                )
                return response_obj
            except Exception as e:
                self.console.log(f"Error parsing response: {e}")
                return ChatCompletionMessage(
                    content="抱歉，处理请求时出现错误。",
                    role='assistant'
                )
        else:
            self.console.log(f"Request failed with status code: {resp.status_code}")
            return ChatCompletionMessage(
                content=f"请求失败 (状态码: {resp.status_code})",
                role='assistant'
            )

        return resp.choices[0].message.content
