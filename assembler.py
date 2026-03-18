# Code is provided by Nestor So

"""
Mini SRC Assembler
Converts assembly instructions to 32-bit machine code
Output format: hex_code   // addr X : instruction = original_instruction
Prints all addresses from 0x00 to 0xFF
"""

import re

class MiniSRCAssembler:
    def __init__(self):
        # Opcode mappings
        self.opcodes = {
            # R-Format (Arithmetic/Logical)
            'add': 0b00000,   # add Ra, Rb, Rc
            'sub': 0b00001,   # sub Ra, Rb, Rc
            'and': 0b00010,   # and Ra, Rb, Rc
            'or': 0b00011,    # or Ra, Rb, Rc
            'shr': 0b00100,   # shr Ra, Rb, Rc
            'shra': 0b00101,  # shra Ra, Rb, Rc
            'shl': 0b00110,   # shl Ra, Rb, Rc
            'ror': 0b00111,   # ror Ra, Rb, Rc
            'rol': 0b01000,   # rol Ra, Rb, Rc
            
            # I-Format (Arithmetic/Logical with immediate)
            'addi': 0b01001,  # addi Ra, Rb, C
            'andi': 0b01010,  # andi Ra, Rb, C
            'ori': 0b01011,   # ori Ra, Rb, C
            
            # I-Format (Multiply/Divide/Neg/Not)
            'div': 0b01100,   # div Ra, Rb
            'mul': 0b01101,   # mul Ra, Rb
            'neg': 0b01110,   # neg Ra, Rb
            'not': 0b01111,   # not Ra, Rb
            
            # I-Format (Load/Store)
            'ld': 0b10000,    # ld Ra, C(Rb) or ld Ra, C
            'ldi': 0b10001,   # ldi Ra, C(Rb) or ldi Ra, C
            'st': 0b10010,    # st C(Rb), Ra or st C, Ra
            
            # J-Format (Jump)
            'jal': 0b10011,   # jal Ra
            'jr': 0b10100,    # jr Ra
            
            # B-Format (Branch)
            'branch': 0b10101, # base opcode for all branches
            
            # J-Format (Input/Output and MFHI/MFLO)
            'in': 0b10110,     # in Ra
            'out': 0b10111,    # out Ra
            'mfhi': 0b11000,   # mfhi Ra
            'mflo': 0b11001,   # mflo Ra
            
            # M-Format (Miscellaneous)
            'nop': 0b11010,    # nop
            'halt': 0b11011,   # halt
        }
        
        # Branch condition encodings
        self.branch_conditions = {
            'brzr': 0b00,  # branch if zero
            'brnz': 0b01,  # branch if not zero
            'brpl': 0b10,  # branch if positive (>=0)
            'brmi': 0b11,  # branch if negative (<0)
        }
        
        self.labels = {}
        self.instructions = {}  # Dictionary to store {address: (machine_code, instruction_text)}
        
    def parse_register(self, reg_str):
        """Parse register string like R5, R4, etc."""
        match = re.search(r'R(\d+)', reg_str.strip())
        if match:
            return int(match.group(1))
        raise ValueError(f"Invalid register format: {reg_str}")
    
    def parse_constant(self, const_str):
        """Parse constant value (hex, decimal, or negative) - use 23-bit two's complement as maximum"""
        const_str = const_str.strip()
        
        if const_str.startswith('0x'):
            return int(const_str, 16)
        
        if re.match(r'^-?\d+$', const_str):
            val = int(const_str)
            if val < 0: # For negative numbers, convert to 23-bit two's complement (max needed)
                return (val + (1 << 23)) & 0x7FFFFF # Two's complement for 23 bits: add 2^23 to negative number
            else:
                return val & 0x7FFFFF  # Mask to 23 bits for positive numbers
        
        if const_str in self.labels:
            return self.labels[const_str]
        
        return 0
    
    def parse_memory_operand(self, operand):
        """Parse memory operand like '6(R5)' or '0x89'"""
        operand = operand.strip()
        
        match = re.match(r'(-?\d+|0x[0-9A-Fa-f]+)\(R(\d+)\)', operand)
        if match:
            offset_str, base_reg_str = match.groups()
            offset = self.parse_constant(offset_str)
            base_reg = self.parse_register(f"R{base_reg_str}")
            return offset, base_reg
        
        return self.parse_constant(operand), 0
    
    def encode_r_format(self, op, ra, rb, rc, unused=0):
        """Encode R-Format instruction"""
        return (op << 27) | (ra << 23) | (rb << 19) | (rc << 15) | (unused & 0x7FFF)
    
    def encode_i_format(self, op, ra, rb, constant):
        """Encode I-Format instruction - constant is 19 bits (bits 18-0)"""
        return (op << 27) | (ra << 23) | (rb << 19) | (constant & 0x7FFFF)
    
    def encode_b_format(self, op, ra, condition, constant):
        """Encode B-Format instruction"""
        return (op << 27) | (ra << 23) | (condition << 19) | (constant & 0x7FFFF)
    
    def encode_j_format(self, op, ra, unused=0, address=0):
        """Encode J-Format instruction"""
        return (op << 27) | (ra << 23) | (unused << 19) | (address & 0x7FFFFF)
    
    def encode_m_format(self, op, unused=0):
        """Encode M-Format instruction"""
        return (op << 27) | (unused & 0x07FFFFFF)
    
    def first_pass(self, lines):
        """First pass to collect labels"""
        address = 0
        for line in lines:
            original_line = line.strip()
            
            if not original_line or original_line.startswith(';'):
                continue
            
            if 'ORG' in original_line:
                match = re.search(r'ORG\s+(\w+)', original_line)
                if match:
                    addr_str = match.group(1)
                    if addr_str.startswith('0x'):
                        address = int(addr_str, 16)
                    else:
                        address = int(addr_str)
                continue
            
            # Only check for label
            if ':' in original_line:
                label_part = original_line.split(':')[0].strip()
                # Check if it's a valid label (not a number)
                if label_part and not label_part[0].isdigit() and not label_part.startswith('0x'):
                    self.labels[label_part] = address
            
            # Remove comment and check if there's an instruction
            if ';' in original_line:
                line_without_comment = original_line.split(';')[0].strip()
            else:
                line_without_comment = original_line
            
            # Remove address prefix if present
            line_without_comment = re.sub(r'^\s*0x[0-9A-Fa-f]+\s+', '', line_without_comment)
            line_without_comment = re.sub(r'^\s*\d+\s+', '', line_without_comment)
            
            # Remove label if present
            if ':' in line_without_comment:
                parts = line_without_comment.split(':')
                line_without_comment = parts[1].strip() if len(parts) > 1 else parts[0].strip()
            
            # Count instruction if there is one
            if line_without_comment and not line_without_comment.startswith('ORG'):
                # Check if it's actually an instruction
                words = line_without_comment.split()
                if words and (words[0].lower() in self.opcodes or words[0].lower() in self.branch_conditions):
                    address += 1
    
    def clean_instruction_for_display(self, line):
        """Clean up instruction for display in comment"""
        # Remove address prefix
        line = re.sub(r'^\s*0x[0-9A-Fa-f]+\s+', '', line)
        line = re.sub(r'^\s*\d+\s+', '', line)
        
        # Remove comment
        if ';' in line:
            line = line.split(';')[0].strip()
        
        return line
    
    def encode_instruction(self, line, current_addr):
        """Encode a single instruction"""
        # Remove comment
        if ';' in line:
            line = line.split(';')[0].strip()
        
        # Remove address prefix (like "0 " or "0x29 ")
        line = re.sub(r'^\s*0x[0-9A-Fa-f]+\s+', '', line)
        line = re.sub(r'^\s*\d+\s+', '', line)
        
        # Remove label if present
        if ':' in line:
            parts = line.split(':')
            line = parts[1].strip() if len(parts) > 1 else parts[0].strip()
        
        if not line:
            return None
        
        parts = line.split()
        mnemonic = parts[0].lower()
        
        operands_str = ' '.join(parts[1:]) if len(parts) > 1 else ''
        operands = [op.strip() for op in operands_str.split(',')] if operands_str else []
        
        # Handle nop and halt
        if mnemonic == 'nop':
            return self.encode_m_format(self.opcodes['nop'])
        
        if mnemonic == 'halt':
            return self.encode_m_format(self.opcodes['halt'])
        
        # R-Format instructions
        if mnemonic in ['add', 'sub', 'and', 'or', 'shr', 'shra', 'shl', 'ror', 'rol']:
            if len(operands) >= 3:
                rd = self.parse_register(operands[0])
                rs1 = self.parse_register(operands[1])
                rs2 = self.parse_register(operands[2])
                return self.encode_r_format(self.opcodes[mnemonic], rd, rs1, rs2)
        
        # I-Format immediate arithmetic
        elif mnemonic in ['addi', 'andi', 'ori']:
            if len(operands) >= 3:
                rt = self.parse_register(operands[0])
                rs = self.parse_register(operands[1])
                imm = self.parse_constant(operands[2])
                return self.encode_i_format(self.opcodes[mnemonic], rt, rs, imm)
        
        # Multiply/Divide
        elif mnemonic in ['mul', 'div']:
            if len(operands) >= 2:
                rs1 = self.parse_register(operands[0])
                rs2 = self.parse_register(operands[1])
                return self.encode_i_format(self.opcodes[mnemonic], rs1, rs2, 0)
        
        # Neg/Not
        elif mnemonic in ['neg', 'not']:
            if len(operands) >= 2:
                rd = self.parse_register(operands[0])
                rs = self.parse_register(operands[1])
                return self.encode_i_format(self.opcodes[mnemonic], rd, rs, 0)
        
        # Load
        elif mnemonic == 'ld':
            if len(operands) >= 2:
                rt = self.parse_register(operands[0])
                if '(' in operands[1]:
                    offset, base = self.parse_memory_operand(operands[1])
                    return self.encode_i_format(self.opcodes['ld'], rt, base, offset)
                else:
                    addr = self.parse_constant(operands[1])
                    return self.encode_i_format(self.opcodes['ld'], rt, 0, addr)
        
        # Load Immediate
        elif mnemonic == 'ldi':
            if len(operands) >= 2:
                rt = self.parse_register(operands[0])
                if '(' in operands[1]:
                    offset, base = self.parse_memory_operand(operands[1])
                    return self.encode_i_format(self.opcodes['ldi'], rt, base, offset)
                else:
                    imm = self.parse_constant(operands[1])
                    return self.encode_i_format(self.opcodes['ldi'], rt, 0, imm)
        
        # Store
        elif mnemonic == 'st':
            if len(operands) >= 2:
                if '(' in operands[0]:
                    offset, base = self.parse_memory_operand(operands[0])
                    rs = self.parse_register(operands[1])
                    return self.encode_i_format(self.opcodes['st'], rs, base, offset)
                else:
                    addr = self.parse_constant(operands[0])
                    rs = self.parse_register(operands[1])
                    return self.encode_i_format(self.opcodes['st'], rs, 0, addr)
        
        # Jump instructions
        elif mnemonic == 'jr':
            if len(operands) >= 1:
                rs = self.parse_register(operands[0])
                return self.encode_j_format(self.opcodes['jr'], rs)
        
        elif mnemonic == 'jal':
            if len(operands) >= 1:
                rs = self.parse_register(operands[0])
                return self.encode_j_format(self.opcodes['jal'], rs)
        
        # Branch instructions
        elif mnemonic in self.branch_conditions:
            if len(operands) >= 2:
                rs = self.parse_register(operands[0])
                target = operands[1]
                
                if target in self.labels:
                    # Calculate relative offset: target_addr - (current_addr + 1)
                    offset = self.labels[target] - (current_addr + 1)
                else:
                    offset = self.parse_constant(target)
                
                condition = self.branch_conditions[mnemonic]
                return self.encode_b_format(self.opcodes['branch'], rs, condition, offset)
        
        # I/O and special instructions
        elif mnemonic in ['in', 'out', 'mfhi', 'mflo']:
            if len(operands) >= 1:
                rd = self.parse_register(operands[0])
                return self.encode_j_format(self.opcodes[mnemonic], rd)
        
        return None
    
    def assemble(self, assembly_text):
        """Assemble the entire program and return formatted output for all addresses up to 0xFF"""
        lines = assembly_text.strip().split('\n')
        
        # First pass to collect labels
        self.first_pass(lines)
        
        # Second pass to encode instructions
        address = 0
        max_address = 0xFF  # Print up to 0xFF (255)
        
        for line in lines:
            original_line = line.rstrip()
            
            # Skip empty lines
            if not original_line:
                continue
            
            # Handle ORG directive - silently update address
            if 'ORG' in original_line:
                match = re.search(r'ORG\s+(\w+)', original_line)
                if match:
                    addr_str = match.group(1)
                    if addr_str.startswith('0x'):
                        new_address = int(addr_str, 16)
                    else:
                        new_address = int(addr_str)
                    
                    # Update address to the new value
                    address = new_address
                continue
            
            # Encode instruction
            machine_code_value = self.encode_instruction(original_line, address)
            if machine_code_value is not None:
                # Format as 8-digit hex
                hex_code = f"{machine_code_value:08X}"
                
                # Clean up the instruction for display
                display_instruction = self.clean_instruction_for_display(original_line)
                
                # Store in instructions dictionary
                self.instructions[address] = (hex_code, display_instruction)
                address += 1
            else:
                # Check if this is a line with an address prefix and instruction (like "0x29 halt")
                addr_inst_match = re.match(r'^\s*(0x[0-9A-Fa-f]+|\d+)\s+(\w+)', original_line)
                if addr_inst_match:
                    # Extract the address from the line
                    addr_part = addr_inst_match.group(1)
                    if addr_part.startswith('0x'):
                        line_addr = int(addr_part, 16)
                    else:
                        line_addr = int(addr_part)
                    
                    # Update address to the line's address
                    address = line_addr
                    
                    # Now encode the instruction
                    inst_part = re.sub(r'^\s*(0x[0-9A-Fa-f]+|\d+)\s+', '', original_line)
                    machine_code_value = self.encode_instruction(inst_part, address)
                    if machine_code_value is not None:
                        hex_code = f"{machine_code_value:08X}"
                        display_instruction = self.clean_instruction_for_display(inst_part)
                        self.instructions[address] = (hex_code, display_instruction)
                        address += 1
        
        # Generate output for all addresses from 0 to max_address
        output_lines = []
        
        for addr in range(max_address + 1):
            if addr in self.instructions:
                hex_code, display_instruction = self.instructions[addr]
                output_lines.append(f"{hex_code}   // addr 0x{addr:02X} : instruction = {display_instruction}")
            else:
                # Fill unused addresses with zeros
                output_lines.append(f"00000000   // addr 0x{addr:02X}")
        
        return output_lines


def main():
    # The given assembly code string
    assembly_code = """
ORG 0
 0 ldi R5, 0x43 ; R5 = 0x43
ldi R5, 6(R5) ; R5 = 0x49
ld R4, 0x89 ; R4 = (0x89) = 0xA7
ldi R4, 4(R4) ; R4 = 0xAB
ld R0, -8(R4) ; R0 = (0xA3) = 0x68
ldi R2, 4 ; R2 = 4
ldi R5, 0x87 ; R5 = 0x87
brmi R5, 3 ; continue with the next instruction (will not branch)
ldi R5, 5(R5) ; R5 = 0x8C
ld R1, -3(R5) ; R1 = (0x8C - 3) = (0x89) = 0xA7
nop
brpl R1, 2 ; continue with the instruction at “target” (will branch)
ldi R3, 7(R5) ; this instruction will not execute
ldi R7, -4(R3) ; this instruction will not execute
target: add R7, R5, R2 ; R7 = 0x90
 addi R1, R1, 3 ; R1 = 0xAA
neg R1, R1 ; R1 = 0xFFFFFF56
not R1, R1 ; R1 = 0xA9
andi R1, R1, 0xF ; R1 = 9
ror R4, R0, R2 ; R4 = 0x80000006
ori R1, R4, 5 ; R1 = 0x80000007
shra R4, R1, R2 ; R4 = 0xF8000000
shr R5, R5, R2 ; R5 = 0x8
st 0xA3, R5 ; (0xA3) = 0x8 new value in memory with address 0xA3
rol R5, R0, R2 ; R5 = 0x680
or R7, R2, R0 ; R7 = 0x6C
and R4, R5, R0 ; R4 = 0
st 0x89(R4), R7 ; (0x89) = 0x6C new value in memory with address 0x89
sub R0, R5, R7 ; R0 = 0x614
shl R4, R5, R2 ; R4 = 0x6800
ldi R7, 7 ; R7 = 7
 ldi R3, 0x19 ; R3 = 0x19
 mul R3, R7 ; HI = 0; LO = 0xAF
 mfhi R1 ; R1 = 0
mflo R6 ; R6 = 0xAF
div R3, R7 ; HI = 4 , LO = 3
 ldi R8, 2(R7) ; R8 = 9 setting up argument registers
 ldi R9, -4(R3) ; R9 = 0x15 R8, R9, R10, and R11
 ldi R10, 3(R6) ; R10 = 0xB2
 ldi R11, 5(R1) ; R11 = 5
 jal R10 ; subA address 0xB2 in R10 into PC; return address 0x29 into R12
 0x29 halt ; upon return, the program halts
subA: ORG 0xB2 ; procedure subA
 0xB2 add R14, R8, R10 ; R13 and R14 are return value registers
 sub R13, R9, R11 ; R14 = 0xBB, R13 = 0x10
 sub R14, R14, R13 ; R14 = 0xAB
 jr R12 ; return from subA procedure with address 0x29 in R12"""

    assembler = MiniSRCAssembler()
    formatted_output = assembler.assemble(assembly_code)
    
    # Output formatted lines
    for line in formatted_output:
        print(line)


if __name__ == "__main__":
    main()
