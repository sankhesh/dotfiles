# DotFiles

Most of my configuration files in one location. I use [dotbot][dotbot] for
bootstrapping configuration files.

## Installation

After cloning this repository, run `install` to automatically set up the
development environment. Note that the script is idempotent: it can safely be
run multiple times.

The installer builds the local GPG agent config from `gnupg/gpg-agent.conf`,
retaining additional local options and backing up an existing config before
changing it. On macOS, it detects `pinentry-mac` in `PATH` and adds its path
as `pinentry-program`. The config is written to `$GNUPGHOME/gpg-agent.conf`,
or `~/.gnupg/gpg-agent.conf` when `GNUPGHOME` is unset.

Install personal agent skills by running `scripts/install-skills.sh` from your
ai-workspace checkout, or `scripts/install-skills.ps1` on native Windows. This
also migrates Claude's old `vtk-gitlab-review` link.
[Shared skill installation](https://github.com/sankhesh/ai-workspace#install-shared-skills-on-each-machine)

## Claude Code accounts

The installer links `claude-work` and `claude-personal` into `~/.local/bin`,
which must be on `PATH`. Each runs Claude Code under its own account, so log in
once in each with `/login`.

`claude-work` uses the default configuration in `~/.claude`, the same one
plain `claude` uses. `claude-personal` keeps its login, history, sessions and
project memory in `~/.claude-personal`. On every launch it links the shared
`settings.json`, `CLAUDE.md`, keybindings, hooks, skills and plugins from
`~/.claude`. It never shares what Claude Code syncs from an account or
organization (`skills/synced`, `plugins/synced`, `plugins/store`). It also
never replaces a file already in `~/.claude-personal`. To use a
personal-only setting, replace that link with a regular file. To add another
account, link `claude/bin/claude-account` as `claude-<name>`.

## VIM setup

This setup assumes that VIM 7.0 or greater is installed on the system.
The install method mentioned [above](#Installation) would create symbolic links
for the following files in the user's HOME directory:

  * .vimrc
  * .vim

### YouCompleteMe plugin
The install also fetches the [YouCompleteMe][youcompleteme] git submodule. To
install YouCompleteMe, simply navigate to the YouCompleteMe folder and run the
`install.sh` script.

    cd ${HOME}/.vim/bundle/YouCompleteMe
    ./install.sh --clang-completer

### Bundles
I use [vundle][vundle] to manage plugins. To install the plugins, run:

    :BundleInstall
from within vim.


[dotbot]:https://github.com/anishathalye/dotbot
[youcompleteme]:https://github.com/Valloric/YouCompleteMe
[vundle]:https://github.com/gmarik/Vundle.vim
