Name:           waysounds
Version:        0.1.0
Release:        1%{?dist}
Summary:        Sound events for MiracleWM from its i3 IPC event stream

License:        MIT
URL:            https://github.com/Boo15mario/waysounds
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
Requires:       python3
Requires:       sox

%description
Waysounds plays a short sound for window and workspace events on
MiracleWM, the Mir-based tiling Wayland compositor, by subscribing
to its i3 IPC event stream: a window opening, closing or taking
focus, and a workspace switch (stereo-panned by the workspace's
position). Audible feedback for window and workspace changes is a
real accessibility aid on the Access OS WM edition: you hear the
change instead of having to poll the screen with a screen reader.

The default sounds are sox synth tones; every event can be remapped
in ~/.config/waysounds/config.json to a sound file or an arbitrary
command. An example configuration is installed under
/usr/share/waysounds. The daemon is started with the session, e.g.
from MiracleWM's startup_apps, as /usr/bin/waysounds.

This package is built for Access OS, a Fedora Remix. It is not
provided or supported by the Fedora Project.

%prep
%autosetup -n %{name}-%{version}

%build
# Nothing to build - a single pure-Python daemon, installed as-is.

%install
install -d %{buildroot}%{_bindir}
install -p -m 0755 waysounds.py %{buildroot}%{_bindir}/waysounds
install -d %{buildroot}%{_datadir}/waysounds
install -p -m 0644 config.example.json \
    %{buildroot}%{_datadir}/waysounds/

%files
%license LICENSE
%doc README.md
%{_bindir}/waysounds
%{_datadir}/waysounds/config.example.json

%changelog
* Fri Dec 18 2026 Alek Don Balaberda <alek@boo15mario.com> - 0.1.0-1
- Initial package of Waysounds 0.1.0 for the Access OS COPR: the
  VM-tested MiracleWM i3-IPC sound-events daemon, installed as
  /usr/bin/waysounds with the example configuration under
  /usr/share/waysounds.
