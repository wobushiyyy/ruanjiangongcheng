# -*- coding: utf-8 -*-
STATUS = ("draft", "reviewed", "signed", "published")
ALLOWED = {
    "draft": {"reviewed"},
    "reviewed": {"signed"},
    "signed": {"published"},
    "published": set(),
}

if __name__ == "__main__":
    print("状态机:", ALLOWED)