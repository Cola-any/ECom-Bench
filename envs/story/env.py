from .tasks import ALL_TASKS as tasks
from .wiki import WIKI
from .extract_scripts import extract_code_from_json
from envs.base import Env
import shutil
from langchain_core.messages import AIMessage
from agent import OFFLINE_SERVER_DIR, OFFLINE_CACHE_DIR, ActionTools
from typing import Dict, List, Optional, Dict, Tuple
from langchain_mcp_adapters.client import MultiServerMCPClient
import time
import os
from datetime import datetime
import traceback
import json
import asyncio
import hashlib

class MockStoryEnv(Env):
    def __init__(
        self,
        user_model: str = "gpt-4o",
        agent_model: str = "gpt-4o",
        task_index: Optional[int] = None,
        console_verbose=None,
    ):
        super().__init__(
            tasks=tasks,
            user_wiki=WIKI,
            user_model=user_model,
            agent_model= agent_model,
            task_index=task_index,
        )
        self.console_verbose = console_verbose
        self.tool_calls = []
        self.data_dir = os.path.join(os.path.dirname(__file__), "data")
        os.makedirs(self.data_dir, mode=0o777,exist_ok=True)

    async def a_run(self, user_strategy, agent_strategy) -> Tuple[float, List[Dict], Dict]:
        self._create_isolated_data()
        try:
            async with MultiServerMCPClient({
            "service": {
                "command": "python",
                "args": [
                    os.path.join(OFFLINE_SERVER_DIR, "server.py"),
                    "--cache_dir",self.cache_dir
                    ],
                "transport": "stdio",
            }
            }) as client_service:
                match user_strategy:
                    case 'human':
                        from user import UserHuman as User
                    case 'based':
                        from user import UserBased as User
                    case 'cot':
                        from user import UserCoT as User
                    case _:
                        raise ValueError(f"Unknown user strategy: {user_strategy}")
                match agent_strategy:
                    case 'llm':
                        from agent import AgentLangChain as Agent
                    case 'human':
                        from agent import AgentHuman as Agent
                    case _:
                        raise ValueError(f"Unknown agent strategy: {agent_strategy}")
                self.customer = User(self.user_model)
                self.service = Agent(agent_model=self.agent_model, mcp_tools=client_service.get_tools())
                self.customer.load_system_prompt(self.user_wiki.format(instruction=self.task.instruction))
                self.service.load_system_prompt(self.agent_wiki)
                self.console_verbose.log(f"\n[bold blue]=== 开始执行任务 ===[/bold blue]")  # Task execution start
                self.console_verbose.log(f"\n[bold green]任务ID: {self.task_index}[/bold green]")  # Task ID
                service_response = "工程师您好，需要什么帮助吗？"
                customer_response = ""
                self.session.append({"role": "assistant", "content": service_response})
                for loop in range(self.max_turn):
                    last_customer_response = customer_response
                    customer_response = await self.customer.call(service_response)
                    customer_response = customer_response if customer_response != last_customer_response else "###STOP###"
                    self.console_verbose.log(f"\n[bold magenta]===============Customer response:===============\n{customer_response}[/bold magenta]")
                    self.session.append({"role": "user", "content": customer_response})
                    if self._is_done(customer_response):
                        break
                    start_time = time.time()
                    service_response = await self.service.call(customer_response)
                    while len(service_response) == 0:
                        service_response = await self.service.call(customer_response)
                    end_time = time.time()
                    self._save_tool_calls(self.service.detail_messages[-1])
                    self.elapsed_time.append(round(end_time - start_time, 3))
                    self.session.append({"role": "assistant", "content": service_response})
                    self.console_verbose.log(f"\n[bold brown]===============Service response:===============\n{service_response}[/bold brown]")           
                self.console_verbose.log(f"\n[bold blue]=== 任务执行完成 ===[/bold blue]")  # Task execution complete
            if loop == self.max_turn :
                print(f"warning!!! 任务执行时间超过 {self.max_turn} 轮")
            
            ################ 
            # 将交互轨迹保存起来
            ################
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            with open(f"./envs/story/session/{self.task_index}_session_{timestamp}.json", "w", encoding="utf-8") as f:
                json.dump(self.session, f, indent=4, ensure_ascii=False, sort_keys=False)
            from langchain_core.messages import BaseMessage
            def serialize_messages(messages):
                result = []
                for msg in messages:
                    if isinstance(msg, BaseMessage):
                        result.append(msg.model_dump())
                    elif isinstance(msg, list):
                        # 递归处理嵌套列表
                        result.extend(serialize_messages(msg))
                    else:
                        # 保持其他类型不变
                        result.append(msg)
                return result
            serializable_messages = serialize_messages(self.service.detail_messages[-1])
            with open(f"./envs/story/session/{self.task_index}_detailed_session_{timestamp}.json", "w", encoding="utf-8") as f:
                json.dump(serializable_messages, f, indent=4, ensure_ascii=False, sort_keys=False)
            
            # TODO 计算分数需要重写
            # reward, reward_actions, reward_searches, reward_outputs, reward_time = self.calculate_reward(self.session, self.elapsed_time, 1)
            # 1. 从交互轨迹中提取代码脚本，与check（如有）合成执行脚本，执行

            # 2. 从交互轨迹提取代码脚本，执行，导出png，使用视觉大模型评测
            try:
                extract_code_from_json(f"./envs/story/session/{self.task_index}_session_{timestamp}.json", "./envs/story/scripts_for_execution")
                schmatic=1
            except:
                schmatic=0

            # 3. 其他针对中间交互轮次的评测计算
            #    a. OCR识别结果判断，如M0, M1, M2, M3是否存在与对话中
            #    b. 沙盒工具是否在工具调用记录里
            #    c. 对话中的关键标记诊断
            keyword_test=self.calculate_keyword_reward()

            reward_time = self.calculate_time_reward(self.elapsed_time, self.max_time_limit)

            detail_reward = {
                'check': 0,                     # 代码的check测试是否通过
                'schmatic': schmatic,           # 导出电路png图像验证是否通过
                'keywords': keyword_test,       # 关键标记诊断是否通过
                'time': reward_time,
            }
            return 1, self.session, detail_reward
        except Exception as e:
            self.console_verbose.log(f"[red]任务：{self.task_index} 异步资源管理错误: {str(e)}[/red]")
            print(traceback.format_exc())
            detail_reward = {
                'action': 0,
                'search': 0,
                'output': 0,
                'time': 0,
            }
            return 0.0, [{"error": str(e)}], detail_reward
        finally:
            # 确保资源清理
            await asyncio.sleep(0.1)  # 给异步资源一些时间清理
    
    def calculate_keyword_reward(self):
        
        def check_keyword_in_list(data_list: list, wordstring: str) -> bool:
            """
            判断关键词是否存在于列表中任意字典的任意 value 里
            """
            for item in data_list:
                for value in item.values():
                    if wordstring in str(value):
                        return True
            return False
        for wordstring in self.task.metadata.keywords:
            if not check_keyword_in_list(self.session, wordstring):
                return 0
        return 1

    def _is_done(self, message: str) -> bool:
        if ("###STOP###" in message and abs(len(message.strip()) - len("###STOP###")) <= 3) or \
            ("###STOP###" in message and ('祝' in message or '再见' in message or '谢' in message)) or \
            ("转人工" in message):  
            return True
        return False
    
    def _create_isolated_data(self):
        # 生成16位随机uuid作为session_id
        import uuid
        self.session_id = str(uuid.uuid4())[:16]
        self.cache_dir = os.path.join(OFFLINE_CACHE_DIR, self.session_id)
        os.makedirs(self.cache_dir, exist_ok=True, mode=0o777)
        os.chmod(self.cache_dir, 0o777)
        # 将data_dir的json文件都复制到cache_dir下
        for file in os.listdir(self.data_dir):
            if file.endswith(".json"):
                shutil.copy(os.path.join(self.data_dir, file), self.cache_dir)
    
    def _remove_isolated_data(self):
        # 删除创建的文件夹
        shutil.rmtree(self.cache_dir)
    
    def _load_data(self, base_dir):
        data = {}
        files = os.listdir(base_dir)
        json_files = [f for f in files if f.endswith('.json')]
        if len(json_files) == 0:
            return data
        else:
            for json_file in json_files:
                file_path = os.path.join(base_dir, json_file)
                file_name = os.path.splitext(json_file)[0]
                with open(file_path, 'r',encoding='utf-8') as f:
                    data[file_name] = json.load(f)
        return data
    
    def _actions_to_tools(self):
        action_tools = ActionTools()
        actions = self.task.metadata.actions
        tools = action_tools.get_available_functions()
        for action in actions:
            for tool in tools:
                if action.name == tool:
                    self.original_data, _ = action_tools.call_function(action.name, data = self.original_data, **action.arguments)
                    break
    
    def _save_tool_calls(self, detail_message):
        for msg in detail_message:
            if type(msg) == AIMessage:
                if msg.additional_kwargs.get("tool_calls"):
                    for tool_call in msg.additional_kwargs["tool_calls"]:
                        self.tool_calls.append(tool_call)
    
    def calculate_time_reward(self, elapsed_time: List[float], max_limit:int):
        """
        计算时间奖励
        :param elapsed_time: 消耗的时间
        :param max_limit: 最大限制
        :param ratio: 比例
        :return: 奖励结果
        """
        avg_time = sum(elapsed_time) / len(elapsed_time)
        if avg_time <= 0:
            raise ValueError("avg_time must be greater than 0")
        elif avg_time > max_limit:
            return 0.0
        else:
            # 使用反比例函数生成平滑曲线，确保在0到0.5之间
            return round((max_limit - avg_time) / (max_limit + avg_time), 3)