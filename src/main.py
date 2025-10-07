#!/usr/bin/env python3
"""
语雀文档智能总结工具 - 增强版
支持多种语雀URL格式，包括nova子域名
"""

import os
import sys
import requests
import json
import re
from typing import Optional, Dict, Any
from datetime import datetime
from urllib.parse import urlparse

# 添加src目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

class Config:
    """配置管理类"""
    def __init__(self):
        load_dotenv()
        
        self.yuque_token = os.getenv('YUQUE_TOKEN')
        self.zhipuai_api_key = os.getenv('ZHIPUAI_API_KEY')
        self.summary_max_length = int(os.getenv('SUMMARY_MAX_LENGTH', 500))
        
        self._validate_config()
    
    def _validate_config(self):
        """验证配置是否完整"""
        missing_vars = []
        
        if not self.yuque_token:
            missing_vars.append('YUQUE_TOKEN')
        if not self.zhipuai_api_key:
            missing_vars.append('ZHIPUAI_API_KEY')
            
        if missing_vars:
            print(f"❌ 缺少必要的环境变量: {', '.join(missing_vars)}")
            print("请检查 .env 文件是否正确配置")
            sys.exit(1)


class YuqueClient:
    """语雀API客户端 - 增强版，支持多种URL格式"""
    
    def __init__(self, token: str):
        self.token = token
        self.base_url = "https://www.yuque.com/api/v2"  # API基地址不变
        self.headers = {
            'X-Auth-Token': token,
            'Content-Type': 'application/json',
            'User-Agent': 'YuqueSummarizer/1.0'
        }
    
    def get_document(self, doc_url: str) -> Optional[Dict[str, Any]]:
        """
        获取语雀文档内容 - 增强版，支持多种URL格式
        """
        print("📥 正在获取语雀文档...")
        
        try:
            # 解析文档信息
            doc_info = self._parse_doc_url(doc_url)
            if not doc_info:
                return None
            
            namespace, repo, doc_id = doc_info
            
            # 构建API URL
            api_url = f"{self.base_url}/repos/{namespace}/{repo}/docs/{doc_id}"
            print(f"🔗 API请求URL: {api_url}")
            
            # 发送请求
            response = requests.get(api_url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            print("✅ 文档获取成功！")
            
            return data['data']
            
        except requests.exceptions.RequestException as e:
            print(f"❌ 网络请求失败: {e}")
            return None
        except Exception as e:
            print(f"❌ 获取文档时发生错误: {e}")
            return None
    
    def _parse_doc_url(self, url: str) -> Optional[tuple]:
        """
        解析语雀文档URL，支持多种格式
        
        Args:
            url: 语雀文档URL，支持：
                - 标准格式: https://www.yuque.com/namespace/repo/doc_id
                - nova格式: https://nova.yuque.com/namespace/repo/doc_id
                - 带参数的URL: https://.../doc_id?singleDoc
                - 带锚点的URL: https://.../doc_id#锚点
        
        Returns:
            (namespace, repo, doc_id) 或 None
        """
        try:
            # 移除查询参数和锚点
            clean_url = url.split('?')[0].split('#')[0]
            
            # 解析URL
            parsed_url = clean_url.rstrip('/').split('/')
            
            print(f"🔍 解析URL: {url}")
            print(f"🔍 清理后URL: {clean_url}")
            print(f"🔍 URL分段: {parsed_url}")
            
            # 检查是否是yuque.com域名（包括子域名）
            yuque_domains = [part for part in parsed_url if 'yuque.com' in part]
            
            if yuque_domains:
                # 找到yuque.com域名在列表中的位置
                domain_index = parsed_url.index(yuque_domains[0])
                
                if len(parsed_url) >= domain_index + 4:
                    namespace = parsed_url[domain_index + 1]
                    repo = parsed_url[domain_index + 2]
                    doc_id = parsed_url[domain_index + 3]
                    
                    print(f"✅ 解析结果: namespace={namespace}, repo={repo}, doc_id={doc_id}")
                    return namespace, repo, doc_id
                else:
                    print("❌ URL路径不完整")
                    print(f"💡 期望格式: https://[子域名.]yuque.com/namespace/repo/doc_id")
                    return None
            else:
                print("❌ 不是语雀文档URL")
                return None
                
        except Exception as e:
            print(f"❌ URL解析失败: {e}")
            return None


class ZhipuAIClient:
    """智谱AI客户端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        self.model = "glm-4"  # 使用GLM-4模型
    
    def summarize_document(self, content: str, max_length: int = 500) -> Optional[str]:
        """
        使用智谱AI总结文档
        """
        print("🤖 正在使用智谱AI总结文档...")
        
        try:
            # 清理和预处理内容
            clean_content = self._preprocess_content(content)
            
            # 构建提示词
            prompt = self._build_summary_prompt(clean_content, max_length)
            
            # 准备请求数据
            request_data = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "max_tokens": max_length,
                "temperature": 0.3,
                "top_p": 0.7
            }
            
            # 设置请求头
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 发送请求
            response = requests.post(
                self.base_url,
                headers=headers,
                json=request_data,
                timeout=60
            )
            response.raise_for_status()
            
            # 解析响应
            result = response.json()
            summary = result['choices'][0]['message']['content']
            
            print("✅ 文档总结成功！")
            return summary.strip()
            
        except requests.exceptions.RequestException as e:
            print(f"❌ API请求失败: {e}")
            if hasattr(e, 'response') and e.response:
                print(f"🔧 错误详情: {e.response.text}")
            return None
        except Exception as e:
            print(f"❌ 总结文档时发生错误: {e}")
            return None
    
    def _preprocess_content(self, content: str) -> str:
        """预处理文档内容"""
        # 移除HTML标签
        clean_text = re.sub(r'<[^>]+>', '', content)
        # 合并多余空白字符
        clean_text = re.sub(r'\s+', ' ', clean_text)
        # 截断过长的内容（智谱AI有上下文长度限制）
        if len(clean_text) > 6000:
            clean_text = clean_text[:6000] + "... [内容已截断]"
        
        print(f"📊 文档长度: {len(clean_text)} 字符")
        return clean_text.strip()
    
    def _build_summary_prompt(self, content: str, max_length: int) -> str:
        """构建总结提示词"""
        return f"""请对以下文档进行专业、准确的总结，要求：

1. 提取核心观点和主要结论
2. 总结关键信息和重要数据  
3. 保持逻辑清晰，结构完整
4. 输出语言简洁明了，易于理解
5. 字数控制在{max_length}字左右

文档内容：
{content}

请开始总结："""


class DocumentSummarizer:
    """文档总结器主类"""
    
    def __init__(self):
        self.config = Config()
        self.yuque_client = YuqueClient(self.config.yuque_token)
        self.ai_client = ZhipuAIClient(self.config.zhipuai_api_key)
    
    def run(self):
        """主运行流程"""
        self._print_welcome()
        
        # 获取文档URL
        doc_url = self._get_document_url()
        if not doc_url:
            return
        
        # 获取文档内容
        document_data = self.yuque_client.get_document(doc_url)
        if not document_data:
            return
        
        # 显示文档基本信息
        self._print_document_info(document_data)
        
        # 进行文档总结
        summary = self.ai_client.summarize_document(
            document_data['body'], 
            self.config.summary_max_length
        )
        
        if not summary:
            return
        
        # 输出总结结果
        self._print_summary_result(summary, doc_url)
        
        # 保存结果
        self._save_summary(summary, doc_url, document_data['title'])
    
    def _print_welcome(self):
        """打印欢迎信息"""
        print("=" * 60)
        print("📚 语雀文档智能总结工具 - 增强版")
        print("🤖 支持多种语雀URL格式（包括nova子域名）")
        print("=" * 60)
        print()
    
    def _get_document_url(self) -> Optional[str]:
        """获取用户输入的文档URL"""
        try:
            print("💡 支持的URL格式:")
            print("   - https://www.yuque.com/namespace/repo/doc_id")
            print("   - https://nova.yuque.com/namespace/repo/doc_id")
            print("   - 带参数格式: https://.../doc_id?singleDoc")
            print("   - 带锚点格式: https://.../doc_id#锚点")
            print()
            
            doc_url = input("请输入语雀文档URL: ").strip()
            
            if not doc_url:
                print("❌ 请输入有效的文档URL")
                return None
            
            # 简单的URL验证
            if 'yuque.com' not in doc_url:
                print("❌ 请输入正确的语雀文档URL")
                print("💡 URL必须包含 'yuque.com' 域名")
                return None
            
            return doc_url
            
        except KeyboardInterrupt:
            print("\n\n👋 用户取消操作，程序退出")
            return None
        except Exception as e:
            print(f"❌ 输入处理失败: {e}")
            return None
    
    def _print_document_info(self, document_data: Dict[str, Any]):
        """打印文档基本信息"""
        print("\n" + "=" * 40)
        print("📄 文档信息")
        print("=" * 40)
        print(f"标题: {document_data.get('title', '未知')}")
        print(f"创建时间: {document_data.get('created_at', '未知')}")
        print(f"更新时间: {document_data.get('updated_at', '未知')}")
        print("=" * 40)
    
    def _print_summary_result(self, summary: str, doc_url: str):
        """打印总结结果"""
        print("\n" + "=" * 60)
        print("📝 文档总结结果")
        print("=" * 60)
        print(summary)
        print("\n" + "=" * 60)
    
    def _save_summary(self, summary: str, doc_url: str, title: str):
        """保存总结结果到文件"""
        try:
            save_choice = input("\n是否保存总结结果到文件？(y/N): ").strip().lower()
            
            if save_choice in ['y', 'yes']:
                # 生成安全的文件名
                safe_title = re.sub(r'[^\w\u4e00-\u9fa5]', '_', title)
                filename = f"summary_{safe_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                
                # 写入文件
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(f"文档标题: {title}\n")
                    f.write(f"文档URL: {doc_url}\n")
                    f.write(f"总结时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("=" * 50 + "\n")
                    f.write("文档总结:\n")
                    f.write("=" * 50 + "\n")
                    f.write(summary)
                    f.write("\n" + "=" * 50 + "\n")
                
                print(f"✅ 总结结果已保存到: {filename}")
            else:
                print("💡 总结结果未保存")
                
        except Exception as e:
            print(f"❌ 保存文件失败: {e}")


def main():
    """程序主入口"""
    try:
        summarizer = DocumentSummarizer()
        summarizer.run()
    except KeyboardInterrupt:
        print("\n\n👋 程序被用户中断")
    except Exception as e:
        print(f"❌ 程序运行出错: {e}")
        print("💡 请检查网络连接和API配置")
    finally:
        print("\n感谢使用语雀文档总结工具！")


if __name__ == "__main__":
    main()