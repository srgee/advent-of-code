
from pathlib import Path
from collections import Counter

def get_input(filename: str) -> str:
    '''Read input file and returns a list of text clean lines (removes end of line characters).'''
    
    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())
    
    return input_lines


def solve(data):
    c = Counter(data)
    sorted_c = sorted(c.keys(), key=lambda x: c[x]) 
    result = 1
    for id in sorted_c[:3]:
        result *= int(id)
    
    return result

if __name__ == '__main__':
    print(f'Sample: {solve(get_input('sample.txt'))}')
    print(f'Solution: {solve(get_input('input.txt'))}')
