"use client";
import React, { useState } from "react";
import "@copilotkit/react-ui/styles.css";
import "./style.css";
import { CopilotKit, useFrontendTool } from "@copilotkit/react-core";
import { CopilotChat } from "@copilotkit/react-ui";

const Chat = () => {
  const [background, setBackground] = useState<string>("--copilot-kit-background-color");

  // useFrontendTool({
  //   name: "change_background",
  //   description:
  //     "Change the background color of the chat. Can be anything that the CSS background attribute accepts. Regular colors, linear of radial gradients etc.",
  //   parameters: [
  //     {
  //       name: "background",
  //       type: "string",
  //       description: "The background. Prefer gradients. Only use when asked.",
  //     },
  //   ],
  //   handler: ({ background }) => {
  //     setBackground(background);
  //     return {
  //       status: "success",
  //       message: `Background changed to ${background}`,
  //     };
  //   },
  // });

  return (
    <div className='flex justify-center items-center h-full w-full' data-testid='background-container' style={{ background }}>
      <div className='h-full w-full md:w-8/10 md:h-8/10 rounded-lg'>
        <CopilotChat
          className='h-full rounded-2xl max-w-6xl mx-auto'
          labels={{ initial: "Hi, I'm an agent. Want to chat?" }}
          suggestions={[
            {
              title: "Run HTF recon",
              message: "Run HTF recon.",
            },
            {
              title: "Run Daily campaign analysis",
              message: "Run Daily campaign analysis.",
            },
          ]}
        />
      </div>
    </div>
  );
};

export default Chat;
