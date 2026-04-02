import re
import base64
from openai import OpenAI

API_SECRET_KEY = "";
BASE_URL = "https://api.zhizengzeng.com/v1/"

def multimodal_chat(messages):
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

    return resp.choices[0].message.content

messages = [
    {
        "role": "user",
        "content": "要求对图片 /home/xiah/ECom-Bench/envs/story/cf783a9a7acc8c2d.jpg 进行描述"
    }
]

response = multimodal_chat(messages)
print(response)