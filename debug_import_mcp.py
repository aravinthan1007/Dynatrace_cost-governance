import importlib
import traceback

mod_name = 'google.adk.tools.mcp_tool'
try:
    mod = importlib.import_module(mod_name)
    print('module loaded')
    print('__all__ =', getattr(mod, '__all__', None))
    attrs = [a for a in dir(mod) if not a.startswith('_')]
    print('public attrs:', attrs)
    print('has McpToolset:', hasattr(mod, 'McpToolset'))
except Exception as e:
    print('import failed:', e)
    traceback.print_exc()

for sub in ['mcp_toolset', 'mcp_tool', 'mcp_session_manager']:
    fq = f'google.adk.tools.mcp_tool.{sub}'
    try:
        m = importlib.import_module(fq)
        print(f'SUCCESS import {fq}')
    except Exception as e:
        print(f'FAILED import {fq}: {e}')
        traceback.print_exc()
