"""Compile the profile chart renderer to browser JavaScript so filtered charts use the same geometry."""

import ast
import json
NL = chr(10)


RUNTIME = r"""
var $truth=function(v){return Array.isArray(v)||v instanceof Set ? (Array.isArray(v)?v.length:v.size)>0 : !!v;};
var $idx=function(a,i){return Array.isArray(a)&&typeof i==='number'&&i<0?a.length+i:i;};
var $get=function(a,i){return a[$idx(a,i)];};
var $put=function(a,i,v){a[$idx(a,i)]=v;};
var $add=function(a,b){return Array.isArray(a)?a.concat(b):a+b;};
var $in=function(v,a){return a instanceof Set?a.has(v):a.indexOf(v)!==-1;};
var $iter=function(a){return Array.from(a);};
var $cmp=function(a,b){
 if(Array.isArray(a)&&Array.isArray(b)){for(var i=0;i<Math.min(a.length,b.length);i++){var c=$cmp(a[i],b[i]);if(c)return c;}return a.length-b.length;}
 return a<b?-1:a>b?1:0;
};
var $choose=function(sign,args,key){
 var a=args.length===1?Array.from(args[0]):args, best=a[0];
 for(var i=1;i<a.length;i++){var c=$cmp(key?key(a[i]):a[i],key?key(best):best);if(c*sign<0)best=a[i];}
 return best;
};
var min=function(){return $choose(1,Array.from(arguments));};
var max=function(){return $choose(-1,Array.from(arguments));};
var $range=function(a,b,c){if(b===undefined){b=a;a=0;}c=c||1;var out=[];for(var i=a;i<b;i+=c)out.push(i);return out;};
var len=function(a){return a instanceof Set?a.size:a.length;};
var abs=Math.abs, float=Number, int=Math.trunc, bool=$truth;
var list=function(a){return Array.from(a);};
var set=function(a){return new Set(a||[]);};
var sorted=function(a){return Array.from(a).sort($cmp);};
var sum=function(a){return Array.from(a).reduce(function(x,y){return x+Number(y);},0);};
var all=function(a){return Array.from(a).every($truth);};
var enumerate=function(a){return Array.from(a,function(v,i){return [i,v];});};
var zip=function(a,b){a=Array.from(a);b=Array.from(b);var out=[];for(var i=0;i<Math.min(a.length,b.length);i++)out.push([a[i],b[i]]);return out;};
var math={ceil:Math.ceil,floor:Math.floor,log10:Math.log10};
var $plain=function(v){var s=String(v);if(/e/i.test(s))s=Number(v).toFixed(20).replace(/0+$/,'').replace(/\.$/,'');return s;};
var rounded=function(value,digits){
 digits=digits||0;
 var s=$plain(value), neg=s.charAt(0)==='-', parts=s.replace(/^[+-]/,'').split('.');
 var whole=parts[0], frac=parts[1]||'';
 var kept=whole+(frac+'0'.repeat(digits)).slice(0,digits);
 var n=BigInt(kept||'0');
 if((frac.charAt(digits)||'0')>='5')n+=BigInt(1);
 var out=n.toString().padStart(digits+1,'0');
 if(digits)out=out.slice(0,-digits)+'.'+out.slice(-digits);
 var result=Number(out);
 return neg&&result!==0?-result:result;
};
var $format=function(v,spec){
 if(!spec)return String(v);
 if(spec==='f'){
   // Python's fixed format always includes six decimal places.
   return Number(v).toFixed(6);
 }
 var m=spec.match(/^(,)?\.(\d+)f$/);
 if(!m)throw new Error('Unsupported chart format: '+spec);
 var digits=Number(m[2]);
 // Match Python's formatting of the underlying binary value; exact ties go to even.
 var absolute=Math.abs(v), s=absolute.toFixed(digits);
 // Python rounds exact halfway values to the nearest even digit.
 var scaled=absolute*Math.pow(10,digits);
 if(Number.isInteger(scaled*2)&&!Number.isInteger(scaled)){
   var lower=Math.floor(scaled);
   var even=lower%2===0?lower:lower+1;
   s=(even/Math.pow(10,digits)).toFixed(digits);
 }
 if(m[1]){var parts=s.split('.');var digitsText=parts[0],grouped='';while(digitsText.length>3){grouped=','+digitsText.slice(-3)+grouped;digitsText=digitsText.slice(0,-3);}parts[0]=digitsText+grouped;s=parts.join('.');}
 return (v<0||Object.is(v,-0)?'-':'')+s;
};
var $rstrip=function(s,c){var end=s.length;while(end>0&&c.indexOf(s.charAt(end-1))!==-1)end--;return s.slice(0,end);};
var esc=function(v){return String(v==null?'':v).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#x27;'}[c];});};
var fixed=function(v,d){return $format(rounded(v,d),',.'+d+'f');};
var deviation=function(v,u,d){if(d==null)d=u==='bps'?0:2;var x=rounded(v,d);return (x>0?'+':x<0?'-':'')+fixed(Math.abs(x),d)+(u==='bps'?' bps':'%');};
var band_text=function(v,u,d){
 if(u==='bps'){var x=rounded(v,1);return '±'+(Number.isInteger(x)?fixed(x,0):fixed(x,1))+' bps';}
 if(d==null)d=1;return '±'+fixed(v,d)+'%';
};
var chart_title=function(label){return label;};
var period_label=function(r){return r.period;};
var short_period=function(r){return r.short;};
var band_half=function(r){return r.band;};
"""


def compile_chart(source):
    tree = ast.parse(source)
    names = {"find_outliers", "nice_step", "ticks_between", "text_width", "overlap", "segment_hits", "render_svg"}

    def target(n):
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, (ast.Tuple, ast.List)):
            return "[" + ", ".join(target(x) for x in n.elts) + "]"
        raise ValueError(ast.dump(n))

    def e(n):
        if isinstance(n, ast.Constant):
            if n.value is None:
                return "null"
            return json.dumps(n.value, ensure_ascii=False)
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, (ast.List, ast.Tuple)):
            return "[" + ", ".join(e(x) for x in n.elts) + "]"
        if isinstance(n, ast.Starred):
            return "..." + e(n.value)
        if isinstance(n, ast.Set):
            return "new Set([" + ", ".join(e(x) for x in n.elts) + "])"
        if isinstance(n, ast.Subscript):
            if isinstance(n.slice, ast.Slice):
                sl = n.slice
                if sl.step:
                    assert isinstance(sl.step, ast.UnaryOp) and ast.literal_eval(sl.step) == -1
                    return f"{e(n.value)}.slice().reverse()"
                args = [e(sl.lower) if sl.lower else "0"]
                if sl.upper:
                    args.append(e(sl.upper))
                return f"{e(n.value)}.slice({', '.join(args)})"
            return f"$get({e(n.value)}, {e(n.slice)})"
        if isinstance(n, ast.BinOp):
            a, b = e(n.left), e(n.right)
            if isinstance(n.op, ast.Add):
                return f"$add({a}, {b})"
            if isinstance(n.op, ast.FloorDiv):
                return f"Math.floor({a} / {b})"
            ops = {ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "**"}
            return f"({a} {ops[type(n.op)]} {b})"
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not):
                return f"(!$truth({e(n.operand)}))"
            if isinstance(n.op, ast.USub):
                return f"(-{e(n.operand)})"
        if isinstance(n, ast.BoolOp):
            op = " && " if isinstance(n.op, ast.And) else " || "
            vals = [f"$truth({e(v)})" for v in n.values]
            return "(" + op.join(vals) + ")"
        if isinstance(n, ast.Compare):
            parts = []
            left = n.left
            for op, right in zip(n.ops, n.comparators):
                a, b = e(left), e(right)
                if isinstance(op, ast.In):
                    parts.append(f"$in({a}, {b})")
                elif isinstance(op, ast.NotIn):
                    parts.append(f"(!$in({a}, {b}))")
                else:
                    ops = {ast.Eq: "===", ast.NotEq: "!==", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Is: "===", ast.IsNot: "!=="}
                    parts.append(f"({a} {ops[type(op)]} {b})")
                left = right
            return "(" + " && ".join(parts) + ")"
        if isinstance(n, ast.IfExp):
            return f"($truth({e(n.test)}) ? {e(n.body)} : {e(n.orelse)})"
        if isinstance(n, ast.JoinedStr):
            return "(" + " + ".join(e(v) if isinstance(v, ast.FormattedValue) else e(v) for v in n.values) + ")"
        if isinstance(n, ast.FormattedValue):
            spec = "".join(v.value for v in n.format_spec.values) if n.format_spec else ""
            return f"$format({e(n.value)}, {json.dumps(spec)})"
        if isinstance(n, ast.Lambda):
            return "((" + ", ".join(a.arg for a in n.args.args) + ") => " + e(n.body) + ")"
        if isinstance(n, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            assert len(n.generators) == 1
            g = n.generators[0]
            cond = " && ".join(f"$truth({e(c)})" for c in g.ifs)
            body = f"$out.push({e(n.elt)});"
            if cond:
                body = f"if ({cond}) {body}"
            # Comprehension variables are local in Python.
            local = sorted({x.id for x in ast.walk(g.target) if isinstance(x, ast.Name)})
            result = f"(() => {{ const $out=[]; for (const $v of $iter({e(g.iter)})) {{ let {', '.join(local)}; {target(g.target)}=$v; {body} }} return $out; }})()"
            return f"new Set({result})" if isinstance(n, ast.SetComp) else result
        if isinstance(n, ast.Call):
            args = [e(a) for a in n.args]
            if isinstance(n.func, ast.Name):
                if n.func.id in ("min", "max") and n.keywords:
                    key = next(k.value for k in n.keywords if k.arg == "key")
                    return f"$choose({1 if n.func.id == 'min' else -1}, [{', '.join(args)}], {e(key)})"
                fn = "$range" if n.func.id == "range" else n.func.id
                return f"{fn}({', '.join(args)})"
            if isinstance(n.func, ast.Attribute):
                obj, attr = e(n.func.value), n.func.attr
                if attr == "append":
                    return f"{obj}.push({', '.join(args)})"
                if attr in ("extend", "update"):
                    if attr == "update":
                        return f"Array.from({args[0]}).forEach($v => {obj}.add($v))"
                    return f"{obj}.push(...{args[0]})"
                if attr == "join":
                    return f"Array.from({args[0]}).join({obj})"
                if attr == "isupper":
                    return f"({obj} !== {obj}.toLowerCase() && {obj} === {obj}.toUpperCase())"
                if attr == "rstrip":
                    return f"$rstrip({obj}, {args[0]})"
                if attr == "to_integral_value":
                    return f"Math.trunc({obj})"
                return f"{obj}.{attr}({', '.join(args)})"
        raise ValueError(f"Unsupported expression: {ast.dump(n)}")

    def block(nodes):
        return NL.join(st(n) for n in nodes)

    def locals_of(fn):
        found = set()

        def visit(n):
            if isinstance(n, (ast.FunctionDef, ast.Lambda, ast.ListComp, ast.GeneratorExp, ast.SetComp)) and n is not fn:
                return
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                found.add(n.id)
            for child in ast.iter_child_nodes(n):
                visit(child)

        visit(fn)
        return sorted(found - {a.arg for a in fn.args.args})

    def st(n):
        if isinstance(n, ast.FunctionDef):
            args = [a.arg for a in n.args.args]
            defaults = n.args.defaults
            for i, d in enumerate(defaults):
                j = len(args) - len(defaults) + i
                args[j] += "=" + e(d)
            local = locals_of(n)
            decl = "var " + ", ".join(local) + ";" + NL if local else ""
            return f"function {n.name}({', '.join(args)}) {{" + NL + decl + block(n.body) + NL + "}"
        if isinstance(n, ast.Assign):
            assert len(n.targets) == 1
            t = n.targets[0]
            if isinstance(t, ast.Subscript):
                return f"$put({e(t.value)}, {e(t.slice)}, {e(n.value)});"
            return f"{target(t)} = {e(n.value)};"
        if isinstance(n, ast.AugAssign):
            assert isinstance(n.op, ast.Add) and isinstance(n.target, ast.Name)
            return f"{n.target.id} = $add({n.target.id}, {e(n.value)});"
        if isinstance(n, ast.Return):
            return "return " + (e(n.value) if n.value else "") + ";"
        if isinstance(n, ast.If):
            return "if ($truth(" + e(n.test) + ")) {" + NL + block(n.body) + NL + "}" + (" else {" + NL + block(n.orelse) + NL + "}" if n.orelse else "")
        if isinstance(n, ast.For):
            return "for (const $loop of $iter(" + e(n.iter) + ")) {" + NL + target(n.target) + "=$loop;" + NL + block(n.body) + NL + "}"
        if isinstance(n, ast.Break):
            return "break;"
        if isinstance(n, ast.Continue):
            return "continue;"
        if isinstance(n, ast.Expr):
            if isinstance(n.value, ast.Constant):
                return ""
            return e(n.value) + ";"
        raise ValueError(f"Unsupported statement: {ast.dump(n)}")

    return NL.join(st(n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names)
