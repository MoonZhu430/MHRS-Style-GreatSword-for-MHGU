"""Node tags (state flags such as super armor and guard point)."""
import chain as c, inspect, textwrap
s=inspect.getsource(c.fd.parse_nodes)
a='            read("II")\n            array(read("i"))\n'; assert s.count(a)==1
s=s.replace("        attr = read(","        tags=[]\n        attr = read(",1)
s=s.replace(a,'            read("II")\n            tags=array(read("i"))\n').replace("out.append(dict(id=ident,","out.append(dict(tags=tags,id=ident,")
ns=dict(vars(c.fd)); exec(s,ns); TN=ns['parse_nodes'](c.d)[0]; TAG=[n['tags'] for n in TN]
