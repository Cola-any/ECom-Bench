import json
import os
import re

def extract_code_from_json(json_file_path, output_dir):
    """
    从JSON文件中提取倒数第二个字典的content内容，并将其中的代码保存为.py文件
    
    Args:
        json_file_path: JSON文件路径
        output_dir: 输出目录路径
    """
    # 读取JSON文件
    with open(json_file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # 获取倒数第二个字典
    if len(data) < 2:
        raise ValueError("JSON文件至少需要包含2个元素")
    
    second_last_dict = data[-2]
    
    # 检查content字段是否存在
    if 'content' not in second_last_dict:
        raise KeyError("倒数第二个字典中没有'content'字段")
    
    content = second_last_dict['content']
    
    # 尝试解析content为JSON（因为content本身是JSON字符串）
    try:
        # 首先尝试直接解析
        code_data = json.loads(content)
    except json.JSONDecodeError:
        # 如果直接解析失败，尝试提取JSON部分
        # 查找content中的JSON对象
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            try:
                code_data = json.loads(json_match.group())
            except json.JSONDecodeError:
                # 如果还是失败，尝试修复常见的JSON格式问题
                # 移除多余的转义字符
                fixed_content = content.replace('\\"', '"').replace('\\\\', '\\')
                # 再次尝试解析
                json_match = re.search(r'\{.*\}', fixed_content, re.DOTALL)
                if json_match:
                    code_data = json.loads(json_match.group())
                else:
                    raise ValueError("无法从content中提取有效的JSON")
        else:
            raise ValueError("content中没有找到有效的JSON对象")
    
    # 检查code字段是否存在
    if 'code' not in code_data:
        raise KeyError("JSON中没有'code'字段")
    
    code = code_data['code']
    
    # 创建输出目录（如果不存在）
    os.makedirs(output_dir, exist_ok=True)
    
    # 生成输出文件名（与JSON文件同名，但扩展名为.py）
    json_filename = os.path.basename(json_file_path)
    base_name = os.path.splitext(json_filename)[0]
    output_filename = f"{base_name}.py"
    output_path = os.path.join(output_dir, output_filename)
    
    # 保存代码到文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(code)
    
    print(f"代码已成功提取并保存到: {output_path}")
    print(f"文件大小: {len(code)} 字符")
    
    return output_path

if __name__ == "__main__":
    # 输入文件路径
    json_file_path = "./envs/story/session/0_session_20260408_135803.json"
    
    # 输出目录
    output_dir = "./envs/story/scripts_for_execution"
    
    try:
        output_path = extract_code_from_json(json_file_path, output_dir)
        
        # 验证文件是否创建成功
        if os.path.exists(output_path):
            print(f"验证: 文件已成功创建")
            # 读取并显示前几行代码
            with open(output_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                print(f"\n文件前5行内容:")
                for i, line in enumerate(lines[:5], 1):
                    print(f"{i}: {line.rstrip()}")
                if len(lines) > 5:
                    print("...")
        else:
            print("错误: 文件创建失败")
            
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()