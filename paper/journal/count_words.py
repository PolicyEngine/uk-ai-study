import re,sys,pathlib
# macros = 1 word, tabular bodies dropped, captions+notes kept, comments/labels/cites handled
def clean(t):
    t=re.sub(r'(?<!\\)%.*','',t)
    t=re.sub(r'\\begin\{tabular\}.*?\\end\{tabular\}','',t,flags=re.S)
    t=re.sub(r'\\dyntable\{.*?\}|\\includegraphics(\[.*?\])?\{.*?\}','',t)
    t=re.sub(r'\\begin\{equation\}.*?\\end\{equation\}',' EQ ',t,flags=re.S)
    t=re.sub(r'\\(label|input|setlength|vspace)\*?(\{[^{}]*\}){1,2}','',t)
    t=re.sub(r'\\cite\w*(\[[^\]]*\])*\{([^}]*)\}',lambda m:' Cite 2020 '*(m[2].count(',')+1),t)
    t=re.sub(r'\\(eqref|ref|url|nolinkurl|href)\{[^}]*\}',' R ',t)
    t=re.sub(r'\$[^$]*\$',' M ',t)
    t=re.sub(r'\\pounds\s*','',t)
    t=re.sub(r'\\(gen|dyn)[A-Za-z]+','9',t)
    t=re.sub(r'\\(begin|end)\{\w+\}(\[.*?\])?|\\[a-zA-Z]+\*?(\[[^\]]*\])?','',t)
    t=re.sub(r"[{}~\\]",' ',t); t=t.replace('---',' ')
    return [w for w in t.split() if re.search(r'\w',w)]
if __name__=='__main__':
    tot=0
    for f in sys.argv[1:]:
        n=len(clean(pathlib.Path(f).read_text())); tot+=n; print(f'{n:6d} {f}')
    print(tot,'total')
