"""API-key provider presets. Hosted model IDs are discovered at runtime."""

CA = 'chat_completions'
RS = 'responses'
AM = 'messages'
GM = 'gemini'

# API destinations are separate from sites that issue keys. Third-party presets
# use the same public-address transport as self-configured gateways.
ROWS = (
    ('openai', 'OpenAI / Codex API', RS, 'https://api.openai.com/v1', '官方模型', 'https://platform.openai.com/api-keys'),
    ('openai-chat', 'OpenAI Chat Completions', CA, 'https://api.openai.com/v1', '官方模型', 'https://platform.openai.com/api-keys'),
    ('anthropic', 'Anthropic Claude', AM, 'https://api.anthropic.com/v1', '官方模型', 'https://console.anthropic.com/settings/keys'),
    ('gemini', 'Google Gemini', GM, 'https://generativelanguage.googleapis.com/v1beta', '官方模型', 'https://aistudio.google.com/apikey'),
    ('deepseek', 'DeepSeek', CA, 'https://api.deepseek.com', '官方模型', 'https://platform.deepseek.com/api_keys'),
    ('xai', 'xAI Grok', CA, 'https://api.x.ai/v1', '官方模型', 'https://console.x.ai'),
    ('kimi-cn', 'Kimi 中国', CA, 'https://api.moonshot.cn/v1', '官方模型', 'https://platform.moonshot.cn'),
    ('kimi', 'Kimi 国际', CA, 'https://api.moonshot.ai/v1', '官方模型', 'https://platform.moonshot.ai'),
    ('kimi-coding', 'Kimi For Coding', AM, 'https://api.kimi.com/coding/v1', '编程套餐', 'https://www.kimi.com/code/'),
    ('kimi-coding-global', 'Kimi For Coding 国际', AM, 'https://api.kimi.ai/coding/v1', '编程套餐', 'https://www.kimi.ai/code'),
    ('qwen-cn', '阿里云百炼千问', CA, 'https://dashscope.aliyuncs.com/compatible-mode/v1', '官方模型', 'https://bailian.console.aliyun.com'),
    ('qwen-global', '阿里云 Model Studio 国际', CA, 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1', '官方模型', 'https://modelstudio.console.alibabacloud.com'),
    ('qwen-coding', '千问 Coding Plan', AM, 'https://coding.dashscope.aliyuncs.com/apps/anthropic/v1', '编程套餐', 'https://bailian.console.aliyun.com'),
    ('qwen-coding-global', 'Qwen Coding Plan 国际', AM, 'https://coding-intl.dashscope.aliyuncs.com/apps/anthropic/v1', '编程套餐', 'https://modelstudio.console.alibabacloud.com'),
    ('zhipu', '智谱 GLM', CA, 'https://open.bigmodel.cn/api/paas/v4', '官方模型', 'https://open.bigmodel.cn'),
    ('zhipu-coding', '智谱 Coding Plan', CA, 'https://open.bigmodel.cn/api/coding/paas/v4', '编程套餐', 'https://open.bigmodel.cn'),
    ('zai', 'Z.ai', CA, 'https://api.z.ai/api/paas/v4', '官方模型', 'https://z.ai'),
    ('zai-coding', 'Z.ai Coding Plan', CA, 'https://api.z.ai/api/coding/paas/v4', '编程套餐', 'https://z.ai'),
    ('minimax-cn', 'MiniMax 中国', CA, 'https://api.minimax.cn/v1', '官方模型', 'https://platform.minimaxi.com'),
    ('minimax', 'MiniMax 国际', CA, 'https://api.minimax.io/v1', '官方模型', 'https://platform.minimax.io'),
    ('mimo', '小米 MiMo', CA, 'https://api.xiaomimimo.com/v1', '官方模型', 'https://platform.xiaomimimo.com'),
    ('mimo-token', '小米 MiMo Token Plan', CA, 'https://token-plan-cn.xiaomimimo.com/v1', '编程套餐', 'https://platform.xiaomimimo.com'),
    ('mistral', 'Mistral AI', CA, 'https://api.mistral.ai/v1', '官方模型', 'https://console.mistral.ai'),
    ('stepfun', '阶跃星辰 StepFun', CA, 'https://api.stepfun.ai/v1', '官方模型', 'https://platform.stepfun.com'),
    ('longcat', 'LongCat', CA, 'https://api.longcat.chat/openai/v1', '官方模型', 'https://longcat.chat'),
    ('nous', 'Nous Research', CA, 'https://inference-api.nousresearch.com/v1', '官方模型', 'https://portal.nousresearch.com'),
    ('volcengine', '火山方舟', CA, 'https://ark.cn-beijing.volces.com/api/v3', '云服务', 'https://console.volcengine.com/ark'),
    ('volcengine-coding', '火山 Coding Plan', AM, 'https://ark.cn-beijing.volces.com/api/coding/v1', '编程套餐', 'https://console.volcengine.com/ark'),
    ('byteplus', 'BytePlus ModelArk Coding', AM, 'https://ark.ap-southeast.bytepluses.com/api/coding/v1', '编程套餐', 'https://console.byteplus.com'),
    ('tencent', '腾讯 Token Plan', CA, 'https://api.lkeap.cloud.tencent.com/plan/v3', '编程套餐', 'https://cloud.tencent.com'),
    ('qianfan', '百度千帆 Token Plan', CA, 'https://qianfan.baidubce.com/v2/tokenplan/personal', '编程套餐', 'https://console.bce.baidu.com/qianfan'),
    ('openrouter', 'OpenRouter', CA, 'https://openrouter.ai/api/v1', '模型聚合', 'https://openrouter.ai/settings/keys'),
    ('siliconflow-cn', '硅基流动中国', CA, 'https://api.siliconflow.cn/v1', '模型聚合', 'https://cloud.siliconflow.cn'),
    ('siliconflow', 'SiliconFlow 国际', CA, 'https://api.siliconflow.com/v1', '模型聚合', 'https://cloud.siliconflow.com'),
    ('modelscope', '魔搭 ModelScope', CA, 'https://api-inference.modelscope.cn/v1', '模型聚合', 'https://modelscope.cn'),
    ('together', 'Together AI', CA, 'https://api.together.xyz/v1', '模型聚合', 'https://api.together.xyz'),
    ('groq', 'Groq', CA, 'https://api.groq.com/openai/v1', '模型聚合', 'https://console.groq.com/keys'),
    ('fireworks', 'Fireworks AI', CA, 'https://api.fireworks.ai/inference/v1', '模型聚合', 'https://fireworks.ai'),
    ('hf', 'Hugging Face Inference Providers', CA, 'https://router.huggingface.co/v1', '模型聚合', 'https://huggingface.co/settings/tokens'),
    ('nvidia', 'NVIDIA NIM', CA, 'https://integrate.api.nvidia.com/v1', '模型聚合', 'https://build.nvidia.com'),
    ('sambanova', 'SambaNova', CA, 'https://api.sambanova.ai/v1', '模型聚合', 'https://cloud.sambanova.ai'),
    ('deepinfra', 'DeepInfra', CA, 'https://api.deepinfra.com/v1/openai', '模型聚合', 'https://deepinfra.com'),
    ('nebius', 'Nebius Token Factory', CA, 'https://api.tokenfactory.nebius.com/v1', '模型聚合', 'https://tokenfactory.nebius.com'),
    ('baseten', 'Baseten', CA, 'https://inference.baseten.co/v1', '模型聚合', 'https://www.baseten.co'),
    ('novita', 'Novita AI', CA, 'https://api.novita.ai/v3/openai', '模型聚合', 'https://novita.ai'),
    ('ollama-cloud', 'Ollama Cloud', CA, 'https://ollama.com/v1', '模型聚合', 'https://ollama.com/settings/keys'),
    ('perplexity', 'Perplexity Agent API', RS, 'https://api.perplexity.ai/v1', '官方模型', 'https://www.perplexity.ai/settings/api'),
    ('vercel', 'Vercel AI Gateway', CA, 'https://ai-gateway.vercel.sh/v1', '云服务', 'https://vercel.com/ai-gateway'),
    ('digitalocean', 'DigitalOcean Inference', CA, 'https://inference.do-ai.run/v1', '云服务', 'https://cloud.digitalocean.com'),
    ('ppio', 'PPIO', CA, 'https://api.ppio.com/openai/v1', '模型聚合', 'https://ppio.com'),
    ('qiniu', '七牛云 Qiniu', CA, 'https://api.qnaigc.com/v1', '模型聚合', 'https://www.qiniu.com'),
    ('compshare', '优云智算 Compshare', CA, 'https://api.modelverse.cn/v1', '模型聚合', 'https://www.compshare.cn'),
    ('jiekou', '接口 AI', CA, 'https://api.jiekou.ai/openai/v1', '模型聚合', 'https://www.jiekou.ai'),
    ('aihubmix', 'AiHubMix', CA, 'https://aihubmix.com/v1', '模型聚合', 'https://aihubmix.com'),
    ('atlascloud', 'AtlasCloud', CA, 'https://api.atlascloud.ai/v1', '模型聚合', 'https://www.atlascloud.ai'),
    ('bailing', '蚂蚁百灵 BaiLing', AM, 'https://api.ant-ling.com/anthropic/v1', '官方模型', 'https://www.ant-ling.com'),
    ('tokenplus', 'TokenPlus', CA, 'https://api.tokenplus.cn/v1', '模型聚合', 'https://www.tokenplus.cn'),
    ('azure', 'Azure OpenAI v1', RS, None, '云服务', 'https://ai.azure.com'),
    ('cloudflare', 'Cloudflare AI Gateway', CA, None, '云服务', 'https://dash.cloudflare.com'),
)
_AUTH = {'azure': 'azure_api_key', 'qwen-coding': 'bearer', 'qwen-coding-global': 'bearer',
         'volcengine-coding': 'bearer', 'byteplus': 'bearer'}


def presets():
    return {identifier: {'label': label, 'url': url, 'protocol': protocol,
                         'auth': _AUTH.get(identifier, 'default'),
                         'group': group, 'key_url': key_url, 'needs_endpoint': url is None, 'pinned': True,
                         'json_mode': identifier in ('openai', 'openai-chat', 'deepseek', 'gemini')}
            for identifier, label, protocol, url, group, key_url in ROWS}


def public_presets(providers):
    fields = ('label', 'url', 'protocol', 'auth', 'group', 'key_url', 'needs_endpoint')
    options = [{'id': identifier, 'protocol': CA, 'auth': 'default'}
               | {key: spec[key] for key in fields if key in spec and (key != 'url' or spec.get('pinned'))}
               for identifier, spec in providers.items()]
    return [{'id': 'custom', 'label': '自定义 API', 'group': '自定义', 'needs_endpoint': True}, *options]
