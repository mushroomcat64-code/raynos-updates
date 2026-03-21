#!/usr/bin/env python3
"""RaynOS Terminal — launches Alacritty or xterm with RaynOS theme"""
import sys, os, subprocess
from pathlib import Path

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--dir",default=str(Path.home()))
    parser.add_argument("--cmd",default=None)
    args=parser.parse_args()

    env=os.environ.copy()
    env["TERM"]="xterm-256color"

    # Try Alacritty first (best), then xterm fallback
    for term,term_args in [
        ("alacritty",["alacritty","--working-directory",args.dir]+
            (["--command","bash","-c",args.cmd] if args.cmd else [])),
        ("xterm",["xterm","-bg","#080808","-fg","#F8F8F8","-fa","Ubuntu Mono","-fs","13"]+
            (["-e",args.cmd] if args.cmd else [])),
    ]:
        if subprocess.run(["which",term],capture_output=True).returncode==0:
            subprocess.Popen(term_args,env=env,cwd=args.dir,start_new_session=True)
            break

if __name__=="__main__": main()
