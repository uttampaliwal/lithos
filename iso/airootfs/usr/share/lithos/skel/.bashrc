# ~/.bashrc - Lithos Cyberpunk Terminal
# Executed by bash for non-login shells

# If not running interactively, don't do anything
case $- in
    *i*) ;;
      *) return;;
esac

# History settings
HISTSIZE=10000
HISTFILESIZE=20000
HISTCONTROL=ignoreboth
HISTTIMEFORMAT="%F %T "

# Append to history, don't overwrite
shopt -s histappend

# Check window size after each command
shopt -s checkwinsize

# Enable color support
alias ls='ls --color=auto'
alias grep='grep --color=auto'
alias fgrep='fgrep --color=auto'
alias egrep='egrep --color=auto'
alias diff='diff --color=auto'

# Cyberpunk aliases
alias ll='ls -alF --color=auto'
alias la='ls -A'
alias l='ls -CF'
alias ..='cd ..'
alias ...='cd ../..'
alias ....='cd ../../..'
alias ~='cd ~'
alias -- -='cd -'

# System aliases
alias update='sudo pacman -Syu'
alias install='sudo pacman -S'
alias remove='sudo pacman -R'
alias search='pacman -Ss'
alias info='pacman -Qi'
alias orphans='pacman -Qdtq'
alias clean='sudo pacman -Sc'

# Lithpkg aliases
alias lpkg='lithpkg'
alias lpkg-install='lithpkg install'
alias lpkg-search='lithpkg search'
alias lpkg-update='lithpkg update'

# Git aliases
alias gs='git status'
alias ga='git add'
alias gc='git commit'
alias gp='git push'
alias gl='git log'
alias gd='git diff'

# Safety aliases
alias rm='rm -i'
alias cp='cp -i'
alias mv='mv -i'
alias mkdir='mkdir -pv'

# Custom functions
mkcd() {
    mkdir -p "$1" || return
    cd "$1" || return
}
extract() {
    if [ -f "$1" ]; then
        case "$1" in
            *.tar.bz2)   tar xjf "$1"   ;;
            *.tar.gz)    tar xzf "$1"   ;;
            *.bz2)       bunzip2 "$1"   ;;
            *.rar)
                if command -v unrar >/dev/null 2>&1; then
                    unrar x "$1"
                else
                    echo "unrar is not installed" >&2
                    return 1
                fi
                ;;
            *.gz)        gunzip "$1"    ;;
            *.tar)       tar xf "$1"    ;;
            *.tbz2)      tar xjf "$1"   ;;
            *.tgz)       tar xzf "$1"   ;;
            *.zip)       unzip "$1"     ;;
            *.Z)         uncompress "$1";;
            *.7z)
                if command -v 7z >/dev/null 2>&1; then
                    7z x "$1"
                else
                    echo "7z is not installed" >&2
                    return 1
                fi
                ;;
            *)           echo "'$1' cannot be extracted via extract()" ;;
        esac
    else
        echo "'$1' is not a valid file"
    fi
}

# System info
sysinfo() {
    echo -e "\033[0;36m╔══════════════════════════════════════════════════╗\033[0m"
    echo -e "\033[0;36m║              SYSTEM INFORMATION                   ║\033[0m"
    echo -e "\033[0;36m╚══════════════════════════════════════════════════╝\033[0m"
    echo -e "\033[0;33mOS:\033[0m      $(cat /etc/os-release | grep PRETTY_NAME | cut -d= -f2 | tr -d '\"')"
    echo -e "\033[0;33mKernel:\033[0m  $(uname -r)"
    echo -e "\033[0;33mUptime:\033[0m  $(uptime -p)"
    echo -e "\033[0;33mCPU:\033[0m     $(lscpu | grep 'Model name' | cut -d: -f2 | xargs)"
    echo -e "\033[0;33mMemory:\033[0m  $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"
    echo -e "\033[0;33mDisk:\033[0m    $(df -h / | awk 'NR==2 {print $3 "/" $2 " (" $5 " used)"}')"
    local gpu="unavailable"
    if command -v lspci >/dev/null 2>&1; then
        gpu="$(lspci | grep VGA | cut -d: -f3 | xargs)"
    fi
    echo -e "\033[0;33mGPU:\033[0m     $gpu"
    echo ""
}

# Custom prompt
PS1='\n\[\033[0;36m\]╔══════════════════════════════════════════════════╗\033[0m\n'
PS1+='\[\033[0;36m\]║\033[0m \[\033[0;33m\]\u\033[0m@\033[0;33m\h\033[0m \[\033[0;36m\]║\033[0m \[\033[0;33m\]\w\033[0m\n'
PS1+='\[\033[0;36m\]╚══════════════════════════════════════════════════╝\033[0m\n'
PS1+='\[\033[0;36m\]❯\033[0m '

# Enable color support for less
export LESS="-R"
export LESSHISTFILE=-

# Default editor
export EDITOR='nvim'
export VISUAL='nvim'

# Local bin
if [ -d "$HOME/.local/bin" ] ; then
    PATH="$HOME/.local/bin:$PATH"
fi

# Node.js
if [ -d "$HOME/.nvm" ] ; then
    export NVM_DIR="$HOME/.nvm"
    [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
    [ -s "$NVM_DIR/bash_completion" ] && \. "$NVM_DIR/bash_completion"
fi

# Python virtual environments
export VIRTUAL_ENV_DISABLE_PROMPT=1
