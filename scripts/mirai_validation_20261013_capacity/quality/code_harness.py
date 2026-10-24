
import builtins, json, sys
allowed_modules = {'math', 'collections', 'itertools', 'typing', 'functools'}
def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in allowed_modules:
        raise ImportError('module blocked: ' + name)
    return builtins.__import__(name, globals, locals, fromlist, level)
names = ['abs','all','any','bool','dict','enumerate','filter','float','frozenset',
         'int','isinstance','issubclass','len','list','map','max','min','next',
         'object','pow','range','repr','reversed','round','set','slice','sorted',
         'str','sum','tuple','type','zip','Exception','ValueError','TypeError',
         'IndexError','KeyError','AssertionError','StopIteration','__build_class__']
safe = {name:getattr(builtins,name) for name in names}
safe['__import__'] = guarded_import
scope = {'__builtins__':safe,'__name__':'candidate'}
source = open(sys.argv[1], encoding='utf-8').read()
checks = open(sys.argv[2], encoding='utf-8').read()
exec(compile(source,'candidate.py','exec'),scope)
exec(compile(checks,'checks.py','exec'),scope)
print(json.dumps({'passed': True}))
