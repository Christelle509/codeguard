import os
import sys

def calculate_total():
    price = 100
    tax = 20
    total = price + tax
    return total

x = "This is a deliberately long line designed to test whether CodeGuard can detect lines that exceed the recommended maximum length."
print(calculate_total())