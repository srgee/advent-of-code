
from pathlib import Path

def get_input(filename: str) -> str:
    '''Read input file and returns a list of text clean lines (removes end of line characters).'''
    
    file_path = Path(__file__).parent / filename
    with file_path.open() as f:
        input_lines = []
        while line := f.readline():
            input_lines.append(line.strip())
    
    return input_lines[0]


def solve(data):
    pattern = 'roygbv'
    indices = {color: i for i, color in enumerate(pattern)}
    pos = 0
    total_distance = 0

    for target in data:
        target_pos = indices[target]
        steps = (target_pos - pos) % len(pattern)
        if steps == 0:
            steps = len(pattern)
        total_distance += steps
        pos = target_pos

    return total_distance
    

if __name__ == '__main__':
    print(f'Sample: {solve(get_input('sample.txt'))}')
    assert solve('roygbv') == 11
    assert solve('vbgyor') == 30
    assert solve('vvvvvv') == 35
    print(f'Solution: {solve(get_input('input.txt'))}')
